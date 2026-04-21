"""OODABackend — Pegasus Backend subclass implementing the OODA decision loop.

Extends Pegasus Simulator's Backend class to inject Observe-Orient-Decide-Act
logic into the Isaac Sim physics loop. Handles phase transitions between
PATROL, INVESTIGATE, and RETURN states. Runs at physics step frequency (~50Hz).

The Backend receives vehicle state from Pegasus at each physics step and returns
motor commands (rotor speeds) back to the thrust model.

Architecture:
    Pegasus Multirotor
      └── OODABackend (this class)
            ├── _observe()  → aggregate sensor + state data
            ├── _orient()   → fuse state + phase context
            ├── _decide()   → PID controller + phase machine
            └── _act()      → rotor mixing via vehicle allocation matrix

Control law ported from Pegasus NonlinearController (BSD-3):
    Outer loop: F_des = -(Kp @ ep) - (Kd @ ev) - (Ki @ ei) + [0,0,m*g]
    Inner loop: tau = -(Kr @ e_R) - (Kw @ e_w), e_R via SO(3)
    Rotor mixing: vehicle.force_and_torques_to_velocities(u_1, tau)
"""

from collections import deque
from dataclasses import asdict
from enum import Enum
import time
from typing import Optional

import numpy as np
from scipy.spatial.transform import Rotation

from thermalsight_ooda.alerts import ThermalAlert
from thermalsight_ooda.event_emitter import EventEmitter

try:
    from pegasus.simulator.logic.backends.backend import Backend
except ImportError:
    # Pegasus not available (e.g., running unit tests outside Docker).
    # Define a minimal stub so OODABackend can still be imported.
    class Backend:
        def __init__(self, config=None):
            self._vehicle = None


class OODAPhase(Enum):
    """OODA state machine phases."""

    PATROL = "PATROL"
    INVESTIGATE = "INVESTIGATE"
    RETURN = "RETURN"


class OODABackend(Backend):
    """Pegasus Backend that implements the full OODA loop for a single drone.

    Methods match the Pegasus Backend interface:
        - update_state(state)     → called each physics step with vehicle state
        - update_sensor(sensor_type, data) → called when sensor produces data
        - update_graphical_sensor(sensor_type, data) → called for camera/lidar
        - input_reference()       → return motor speed references to thrust model
        - update(dt)              → main OODA loop tick each physics step
        - start() / stop() / reset() → simulation lifecycle callbacks
    """

    def __init__(
        self,
        vehicle_id: int = 0,
        wind_manager=None,
        log_dir=None,
        event_emitter: Optional[EventEmitter] = None,
    ):
        super().__init__(config=None)

        self._vehicle_id = vehicle_id
        self._wind_manager = wind_manager
        self._log_dir = log_dir or "/workspace/starlink/logs"

        # Pandora-hybrid dashboard event stream (null-safe for headless tests).
        self._event_emitter = event_emitter
        self._ooda_cycle_id = 0
        self._last_telemetry_emit_time = 0.0

        # Thermal field data (cached at 1Hz by simulation loop)
        self._thermal_data = None
        self._investigate_positions = {}  # rack_id → [x, y, z] hover position
        self._phase_transition_cooldown = 2.0  # seconds between phase changes
        self._last_transition_time = (
            -self._phase_transition_cooldown
        )  # allow first trigger

        # MPC optimizer (set by simulation loop)
        self._mpc_optimizer = None
        self._thermal_field = None  # Reference for applying cooling boosts
        self._ambient_temp_f = 95.0  # Cached ambient temp for MPC
        self._investigate_rack_id = None  # Track which rack we're investigating

        # Guard: don't send commands until we have state
        self._received_first_state = False

        # OODA phase state machine
        self._phase = OODAPhase.PATROL
        self._phase_start_time = 0.0
        self._sim_time = 0.0

        # Vehicle state (updated each physics step by Pegasus)
        self._position = np.zeros(3)
        self._velocity = np.zeros(3)
        self._rotation: Rotation = Rotation.identity()
        self._angular_velocity = np.zeros(3)

        # Latest sensor data cache
        self._sensor_data = {}

        # --- Outer loop: Position PID ---
        # Z-axis gains boosted vs XY to maintain altitude during lateral maneuvers.
        # During waypoint transitions the drone tilts, reducing vertical thrust by
        # cos(tilt). Stiffer Kp_z/Ki_z/Kd_z compensates for this coupling.
        self._Kp = np.diag([10.0, 10.0, 22.0])
        self._Kd = np.diag([8.5, 8.5, 15.0])
        self._Ki = np.diag([1.5, 1.5, 5.0])
        self._integral_error = np.zeros(3)
        self._integral_limit = 5.0  # Anti-windup clamp

        # --- Inner loop: Attitude ---
        self._Kr = np.diag([3.5, 3.5, 3.5])
        self._Kw = np.diag([0.5, 0.5, 0.5])

        # Vehicle dynamics
        self._mass = 1.50  # Iris mass in kg (Pegasus default)
        self._g = 9.81  # Gravity m/s^2

        # Target waypoint (set by patrol pattern or investigate command)
        self._target_position = np.array([0.0, 0.0, 1.5])

        # Patrol waypoints (placeholder positions — rack layout comes Day 4)
        self._patrol_waypoints = [
            np.array([0.0, 0.0, 1.5]),  # Start/home position
            np.array([2.0, 0.0, 1.5]),  # Aisle 1 end
            np.array([2.0, 3.0, 1.5]),  # Cross to Aisle 2
            np.array([0.0, 3.0, 1.5]),  # Aisle 2 end
        ]
        self._current_waypoint_idx = 0
        self._waypoint_reach_threshold = 0.3  # meters

        # Motor command output (4 rotors for Iris quadcopter)
        self._motor_references = [0.0, 0.0, 0.0, 0.0]

        # INVESTIGATE phase config
        self._investigate_timeout = 15.0  # seconds (safety timeout)
        self._investigate_arrival_time = None  # set when drone reaches target

        # Waypoint queue for multi-segment routes (from WaypointRouter)
        self._waypoint_queue: deque = deque()

        # Aisle-aware router (set externally after config is loaded)
        self._router = None

        # Rack investigate aisle mapping (rack_id → aisle number)
        self._investigate_aisles: dict = {}

        # Emergency fallback flag — allows one fallback per INVESTIGATE cycle.
        # Reset on successful PATROL re-entry.
        self._return_fallback_used = False

        # --- Performance logging ---
        self._log_time = []
        self._log_position = []
        self._log_target = []
        self._log_ep = []
        self._log_ev = []
        self._log_eR = []
        self._log_ew = []
        self._log_loop_ms = []

    # =========================================================================
    # Pegasus Backend Lifecycle
    # =========================================================================

    def start(self):
        """Called by Pegasus when simulation starts."""
        self._reset_state()

    def stop(self):
        """Called by Pegasus when simulation stops. Save logs for validation."""
        self._save_logs()

    def reset(self):
        """Called by Pegasus when simulation resets."""
        self._reset_state()

    def _reset_state(self):
        """Reset controller state for a fresh run."""
        self._received_first_state = False
        self._sim_time = 0.0
        self._integral_error = np.zeros(3)
        self._phase = OODAPhase.PATROL
        self._phase_start_time = 0.0
        self._last_transition_time = -self._phase_transition_cooldown
        self._thermal_data = None
        self._investigate_rack_id = None
        self._investigate_arrival_time = None
        self._return_fallback_used = False
        self._last_telemetry_emit_time = 0.0
        self._waypoint_queue.clear()
        self._current_waypoint_idx = 0
        self._target_position = self._patrol_waypoints[0].copy()
        self._motor_references = [0.0, 0.0, 0.0, 0.0]
        self._log_time.clear()
        self._log_position.clear()
        self._log_target.clear()
        self._log_ep.clear()
        self._log_ev.clear()
        self._log_eR.clear()
        self._log_ew.clear()
        self._log_loop_ms.clear()

    # =========================================================================
    # Dashboard Event Emission (Pandora-hybrid, Day 7)
    # =========================================================================

    def _emit(self, event_type: str, payload: dict) -> None:
        """Null-safe wrapper — no-op when event_emitter was not injected."""
        if self._event_emitter is not None:
            self._event_emitter.emit(event_type, payload)

    def _location_for_rack(self, rack_id: str) -> str:
        """Operator-facing location string for the Hazard Log.

        Aisle comes from the loaded config (``self._investigate_aisles`` is
        populated from ``config/rack_layout.yaml``'s ``investigate_aisle``
        field — the single source of truth per Day 7 ruling G).
        """
        try:
            idx = int(rack_id.split("_")[1])
        except (IndexError, ValueError):
            idx = 0
        if idx <= 4:
            row = "A"
        elif idx <= 8:
            row = "B"
        else:
            row = "C"
        aisle = self._investigate_aisles.get(rack_id, "?")
        return f"Row {row} Aisle {aisle}"

    def _emit_telemetry(self) -> None:
        """Snapshot current drone state to the event stream (2 Hz)."""
        hot_rack = None
        if self._thermal_data:
            rid, temp = max(self._thermal_data.items(), key=lambda item: item[1])
            hot_rack = {"id": rid, "temperature_c": round(float(temp), 2)}
        current_aisle = (
            self._router.current_aisle(self._position)
            if self._router is not None
            else None
        )
        self._emit(
            "telemetry",
            {
                "timestamp": round(self._sim_time, 3),
                "drone_position": [round(float(x), 3) for x in self._position],
                "current_aisle": current_aisle,
                "hot_rack": hot_rack,
                "ambient_f": round(float(self._ambient_temp_f), 2),
                "phase": self._phase.value,
            },
        )

    def _save_logs(self):
        """Save performance logs to .npz for validate_hover.py."""
        if not self._log_time:
            return
        try:
            import os

            os.makedirs(self._log_dir, exist_ok=True)
            np.savez(
                os.path.join(self._log_dir, "ooda_flight_log.npz"),
                time=np.array(self._log_time),
                position=np.vstack(self._log_position),
                target=np.vstack(self._log_target),
                ep=np.vstack(self._log_ep),
                ev=np.vstack(self._log_ev),
                eR=np.vstack(self._log_eR),
                ew=np.vstack(self._log_ew),
                loop_ms=np.array(self._log_loop_ms),
            )
            print(f"[OODABackend] Flight log saved ({len(self._log_time)} samples)")
        except Exception as e:
            print(f"[OODABackend] Failed to save logs: {e}")

    # =========================================================================
    # Thermal Data Interface (called from simulation loop at ~1Hz)
    # =========================================================================

    def set_thermal_data(self, thermal_data):
        """Cache latest thermal field data for use in the OODA loop.

        Called from the simulation loop at ~1Hz. The OODA loop reads this
        cached data at 50Hz without recomputing.

        Args:
            thermal_data: dict[str, float] mapping rack_id to temperature °C.
        """
        self._thermal_data = thermal_data

    def set_investigate_positions(self, positions):
        """Set precomputed investigate hover positions for each rack.

        Args:
            positions: dict mapping rack_id → [x, y, z] investigate position
                       (0.8m in front of rack face at patrol altitude).
        """
        self._investigate_positions = positions

    def set_investigate_aisles(self, aisles):
        """Set rack_id → investigate aisle number mapping.

        Args:
            aisles: dict mapping rack_id → int (1 or 2).
        """
        self._investigate_aisles = aisles

    def set_router(self, router):
        """Set the aisle-aware WaypointRouter for cross-aisle path planning."""
        self._router = router

    def set_mpc_optimizer(self, mpc_optimizer, thermal_field):
        """Set MPC optimizer and thermal field reference for cooling feedback.

        Args:
            mpc_optimizer: ThermalMPCOptimizer instance.
            thermal_field: ThermalFieldNode instance (for applying cooling boosts).
        """
        self._mpc_optimizer = mpc_optimizer
        self._thermal_field = thermal_field

    def set_ambient_temp_f(self, ambient_temp_f):
        """Cache current ambient temperature for MPC computation."""
        self._ambient_temp_f = ambient_temp_f

    # =========================================================================
    # Pegasus Backend Interface
    # =========================================================================

    def initialize(self, vehicle):
        """Called by Pegasus Vehicle.__init__ to register the vehicle reference."""
        self._vehicle = vehicle

    @property
    def vehicle(self):
        """Get the Pegasus vehicle reference."""
        return self._vehicle

    def update_state(self, state):
        """Observe: receive vehicle state from Pegasus at each physics step.

        Args:
            state: Pegasus State with position (ENU), attitude [qx,qy,qz,qw],
                   linear_velocity (ENU), angular_velocity (FLU body).
        """
        self._position = state.position
        self._rotation = Rotation.from_quat(state.attitude)
        self._velocity = state.linear_velocity
        self._angular_velocity = state.angular_velocity
        self._received_first_state = True

    def update_sensor(self, sensor_type: str, data):
        """Observe: receive sensor data (IMU, barometer, GPS, magnetometer)."""
        self._sensor_data[sensor_type] = data

    def update_graphical_sensor(self, sensor_type: str, data):
        """Observe: receive graphical sensor data (camera, depth, lidar)."""
        self._sensor_data[f"graphical_{sensor_type}"] = data

    def input_reference(self):
        """Act: return motor speed references to Pegasus thrust model.

        Returns:
            list: Motor angular velocities [rad/s] for 4 rotors.
        """
        return self._motor_references

    def update(self, dt: float):
        """Main OODA loop — called every physics step (~50Hz) by Pegasus.

        Budget: < 20ms total (success criterion from CLAUDE.md).
        """
        loop_start_ns = time.perf_counter_ns()
        self._sim_time += dt

        if not self._received_first_state:
            return

        # --- OBSERVE ---
        observation = self._observe()

        # --- ORIENT ---
        oriented_state = self._orient(observation)

        # --- DECIDE ---
        control_output = self._decide(oriented_state, dt)

        # --- ACT ---
        self._act(control_output)

        # --- DASHBOARD TELEMETRY (2 Hz via sim-time delta) ---
        if self._sim_time - self._last_telemetry_emit_time >= 0.5:
            self._emit_telemetry()
            self._last_telemetry_emit_time = self._sim_time

        # --- WIND DISTURBANCE (external force on rigid body) ---
        if self._wind_manager is not None and self._vehicle is not None:
            wind_force = self._wind_manager.compute_net_force(self._position)
            if np.linalg.norm(wind_force) > 0.01:
                try:
                    self._vehicle.apply_force(wind_force.tolist(), body_part="/body")
                except Exception:
                    pass  # apply_force not available outside Isaac Sim

        # --- LOGGING ---
        elapsed_ms = (time.perf_counter_ns() - loop_start_ns) / 1_000_000
        self._log_time.append(self._sim_time)
        self._log_position.append(self._position.copy())
        self._log_target.append(self._target_position.copy())
        self._log_ep.append(control_output.get("ep", np.zeros(3)))
        self._log_ev.append(control_output.get("ev", np.zeros(3)))
        self._log_eR.append(control_output.get("eR", np.zeros(3)))
        self._log_ew.append(control_output.get("ew", np.zeros(3)))
        self._log_loop_ms.append(elapsed_ms)

        if elapsed_ms > 20.0:
            print(
                f"[OODABackend] WARNING: OODA loop took {elapsed_ms:.1f}ms (budget 20ms)"
            )

    # =========================================================================
    # OODA Internal Methods
    # =========================================================================

    def _observe(self):
        """Aggregate vehicle state into structured observation."""
        return {
            "position": self._position,
            "velocity": self._velocity,
            "rotation": self._rotation,
            "angular_velocity": self._angular_velocity,
            "sensors": self._sensor_data,
            "thermal_data": self._thermal_data,
        }

    def _orient(self, observation):
        """Fuse observation with phase context and thermal alerts."""
        self._update_phase(observation.get("thermal_data"))

        return {
            **observation,
            "phase": self._phase,
            "target_position": self._target_position,
        }

    def _advance_waypoint_queue(self):
        """If current target reached and queue non-empty, advance to next.

        Returns True if a waypoint was popped (target changed).
        """
        dist = np.linalg.norm(self._position - self._target_position)
        if dist < self._waypoint_reach_threshold and self._waypoint_queue:
            self._target_position = self._waypoint_queue.popleft()
            self._integral_error = np.zeros(3)  # Reset PID integrator
            return True
        return False

    def _update_phase(self, thermal_data=None):
        """Evaluate and execute phase transitions with thermal anomaly triggers.

        PATROL: cycle waypoints. Thermal anomaly (>85°C) triggers INVESTIGATE.
        INVESTIGATE: fly routed path to rack, dwell 3s, then RETURN.
        RETURN: fly routed path to nearest patrol waypoint, then PATROL.

        All cross-aisle motion is routed through row-end transit nodes by the
        WaypointRouter to avoid diagonal paths through rack collision volumes.
        """
        # Drain waypoint queue before phase-specific logic
        self._advance_waypoint_queue()

        phase_elapsed = self._sim_time - self._phase_start_time
        cooldown_ok = (
            self._sim_time - self._last_transition_time
        ) >= self._phase_transition_cooldown

        if self._phase == OODAPhase.PATROL:
            # Waypoint reached — advance patrol pattern (only if queue empty)
            if not self._waypoint_queue:
                dist = np.linalg.norm(self._position - self._target_position)
                if dist < self._waypoint_reach_threshold:
                    self._current_waypoint_idx = (self._current_waypoint_idx + 1) % len(
                        self._patrol_waypoints
                    )
                    self._target_position = self._patrol_waypoints[
                        self._current_waypoint_idx
                    ].copy()
                    self._integral_error = np.zeros(3)
                    print(
                        f"[OODABackend] PATROL: waypoint "
                        f"{self._current_waypoint_idx} "
                        f"→ {self._target_position}"
                    )

            # Thermal anomaly triggers INVESTIGATE (requires cooldown)
            if cooldown_ok and thermal_data is not None:
                hottest_id = None
                hottest_temp = 0.0
                for rack_id, temp in thermal_data.items():
                    if temp > 85.0 and temp > hottest_temp:
                        hottest_id = rack_id
                        hottest_temp = temp
                if hottest_id is not None and hottest_id in self._investigate_positions:
                    # Don't trigger while in the transit zone (mid cross-aisle).
                    # The drone will enter a defined aisle within seconds and
                    # trigger then. This avoids routing from an unsafe Y.
                    in_transit = (
                        self._router is not None
                        and self._router.current_aisle(self._position) is None
                    )
                    if not in_transit:
                        target = np.array(self._investigate_positions[hottest_id])
                        to_aisle = self._investigate_aisles.get(hottest_id)

                        # Route via WaypointRouter (safe cross-aisle path)
                        if self._router is not None:
                            route = self._router.route(
                                self._position, target, to_aisle=to_aisle
                            )
                        else:
                            route = [target]

                        self._investigate_rack_id = hottest_id
                        self._ooda_cycle_id += 1
                        print(
                            f"[OODA] Phase: PATROL → INVESTIGATE | "
                            f"{hottest_id} at {hottest_temp:.1f}°C "
                            f"({len(route)} waypoints)"
                        )
                        alert = ThermalAlert(
                            timestamp=round(self._sim_time, 3),
                            location=self._location_for_rack(hottest_id),
                            rack_id=hottest_id,
                            temperature_c=round(float(hottest_temp), 2),
                            severity="CRITICAL",
                            drone_id=f"drone{self._vehicle_id}",
                            ooda_cycle_id=self._ooda_cycle_id,
                        )
                        self._emit("thermal_alert", asdict(alert))
                        self._emit(
                            "agent_diagnostic",
                            {
                                "timestamp": round(self._sim_time, 3),
                                "state": "INITIATING_EVALUATION",
                                "ooda_cycle_id": self._ooda_cycle_id,
                                "recommendation": None,
                                "latency_ms": None,
                                "dispatch_accuracy_pct": None,
                                "reasoning_append": None,
                            },
                        )
                        self._apply_mpc_cooling(hottest_id, hottest_temp)
                        self._transition_to(
                            OODAPhase.INVESTIGATE,
                            route=route,
                            reason="thermal_anomaly",
                        )

        elif self._phase == OODAPhase.INVESTIGATE:
            # Don't evaluate dwell until queue is drained (still in transit)
            if self._waypoint_queue:
                # Safety timeout applies even during transit
                if phase_elapsed > self._investigate_timeout:
                    print(
                        f"[OODA] Phase: INVESTIGATE → RETURN | timeout "
                        f"({phase_elapsed:.1f}s)"
                    )
                    self._transition_to(OODAPhase.RETURN, reason="transit_timeout")
                return

            dist = np.linalg.norm(self._position - self._target_position)
            at_target = dist < self._waypoint_reach_threshold

            # Track arrival time for dwell (excludes transit time)
            if at_target and self._investigate_arrival_time is None:
                self._investigate_arrival_time = self._sim_time

            dwell_elapsed = 0.0
            if self._investigate_arrival_time is not None:
                dwell_elapsed = self._sim_time - self._investigate_arrival_time

            if at_target and dwell_elapsed > 3.0:
                print(
                    f"[OODA] Phase: INVESTIGATE → RETURN | dwell complete "
                    f"({dwell_elapsed:.1f}s)"
                )
                self._transition_to(OODAPhase.RETURN, reason="dwell_complete")
            elif phase_elapsed > self._investigate_timeout:
                print(
                    f"[OODA] Phase: INVESTIGATE → RETURN | timeout "
                    f"({phase_elapsed:.1f}s)"
                )
                self._transition_to(OODAPhase.RETURN, reason="arrival_timeout")

        elif self._phase == OODAPhase.RETURN:
            # Wait for queue to drain before checking arrival
            if self._waypoint_queue:
                return
            dist = np.linalg.norm(self._position - self._target_position)
            if dist < self._waypoint_reach_threshold:
                print("[OODA] Phase: RETURN → PATROL | waypoint reached")
                self._transition_to(OODAPhase.PATROL, reason="waypoint_reached")

    def _apply_mpc_cooling(self, rack_id, current_temp):
        """Compute MPC cooling action and apply boost to thermal field."""
        if self._mpc_optimizer is None:
            return
        action = self._mpc_optimizer.compute_cooling_action(
            rack_id, current_temp, self._ambient_temp_f
        )
        print(
            f"[MPC] {rack_id} at {current_temp:.1f}°C → "
            f"cooling boost {action['cooling_boost']:.1f}x | "
            f"J={action['cost_value']:.1f} | {action['recommended_action']}"
        )
        if self._thermal_field is not None:
            self._thermal_field.apply_cooling_boost(rack_id, action["cooling_boost"])

    def _transition_to(self, new_phase, route=None, reason: str = "transition"):
        """Execute a phase transition.

        Args:
            new_phase: Target OODAPhase.
            route: List of waypoints from WaypointRouter. First becomes
                   _target_position, rest enqueued. If None, phase-specific
                   default logic applies.
            reason: Short tag for the dashboard's ``phase_change`` event.
        """
        prev_phase = self._phase
        self._phase = new_phase
        self._phase_start_time = self._sim_time
        self._last_transition_time = self._sim_time
        self._integral_error = np.zeros(3)
        self._waypoint_queue.clear()
        self._investigate_arrival_time = None

        self._emit(
            "phase_change",
            {
                "timestamp": round(self._sim_time, 3),
                "from": prev_phase.value,
                "to": new_phase.value,
                "ooda_cycle_id": self._ooda_cycle_id,
                "reason": reason,
            },
        )

        # If a pre-computed route is provided, load it
        if route is not None and len(route) > 0:
            self._target_position = route[0].copy()
            for wp in route[1:]:
                self._waypoint_queue.append(wp.copy())
            return

        if new_phase == OODAPhase.PATROL:
            # Successful PATROL re-entry — reset fallback flag
            self._return_fallback_used = False
            # Resume patrol at nearest same-aisle waypoint
            if self._router is not None:
                idx, wp = self._router.nearest_same_aisle_waypoint(
                    self._position, self._patrol_waypoints
                )
            else:
                idx, wp = 0, self._patrol_waypoints[0].copy()
                min_dist = float("inf")
                for i, w in enumerate(self._patrol_waypoints):
                    d = float(np.linalg.norm(self._position - w))
                    if d < min_dist:
                        min_dist = d
                        idx, wp = i, w.copy()
            self._current_waypoint_idx = idx
            self._target_position = wp

        elif new_phase == OODAPhase.RETURN:
            # Route back to nearest same-aisle patrol waypoint
            if self._router is not None:
                try:
                    idx, wp = self._router.nearest_same_aisle_waypoint(
                        self._position, self._patrol_waypoints
                    )
                    ret_route = self._router.route(self._position, wp)
                    self._current_waypoint_idx = idx
                    self._target_position = ret_route[0].copy()
                    for rwp in ret_route[1:]:
                        self._waypoint_queue.append(rwp.copy())
                except AssertionError:
                    # Emergency fallback: drone is in transit zone at unsafe Y.
                    # One fallback allowed per INVESTIGATE cycle.
                    self._emergency_return_fallback()
            else:
                idx, wp = 0, self._patrol_waypoints[0].copy()
                min_dist = float("inf")
                for i, w in enumerate(self._patrol_waypoints):
                    d = float(np.linalg.norm(self._position - w))
                    if d < min_dist:
                        min_dist = d
                        idx, wp = i, w.copy()
                self._current_waypoint_idx = idx
                self._target_position = wp

    def _emergency_return_fallback(self):
        """Emergency RETURN when router fails (transit zone at unsafe Y).

        Picks the Euclidean-nearest patrol node whose straight-line path does
        not intersect any rack AABB. Allowed once per INVESTIGATE cycle.
        Logs activation to docs/day6-route-log.json.
        """
        import json
        import os

        if self._return_fallback_used:
            raise RuntimeError(
                f"Emergency return fallback already used this cycle. "
                f"Drone at ({self._position[0]:.2f}, {self._position[1]:.2f}, "
                f"{self._position[2]:.2f})"
            )

        # Sort patrol waypoints by distance
        scored = []
        for i, wp in enumerate(self._patrol_waypoints):
            d = float(np.linalg.norm(self._position - wp))
            scored.append((d, i, wp))
        scored.sort()

        chosen_idx = None
        chosen_wp = None
        reason = None
        for dist, i, wp in scored:
            if self._router.segment_clear_of_racks(self._position, wp):
                chosen_idx = i
                chosen_wp = wp.copy()
                reason = f"nearest safe (dist={dist:.2f}m, wp_idx={i})"
                break
            else:
                reason = f"wp_idx={i} rejected — segment intersects rack"

        if chosen_wp is None:
            # All 4 patrol nodes intersect racks — unrecoverable
            state_dump = {
                "position": self._position.tolist(),
                "velocity": self._velocity.tolist(),
                "phase": self._phase.value,
                "sim_time": self._sim_time,
                "target": self._target_position.tolist(),
            }
            raise RuntimeError(
                f"Emergency return: all 4 patrol nodes have rack intersections. "
                f"State: {json.dumps(state_dump)}"
            )

        self._current_waypoint_idx = chosen_idx
        self._target_position = chosen_wp
        self._return_fallback_used = True

        print(
            f"[OODA] EMERGENCY RETURN fallback | "
            f"pos=({self._position[0]:.2f}, {self._position[1]:.2f}, "
            f"{self._position[2]:.2f}) → wp{chosen_idx} | {reason}"
        )
        self._emit(
            "phase_change",
            {
                "timestamp": round(self._sim_time, 3),
                "from": self._phase.value,
                "to": self._phase.value,
                "ooda_cycle_id": self._ooda_cycle_id,
                "reason": "emergency_fallback",
            },
        )

        # Log to docs/day6-route-log.json
        log_entry = {
            "timestamp_s": round(self._sim_time, 2),
            "drone_position": [round(float(x), 4) for x in self._position],
            "chosen_waypoint_idx": chosen_idx,
            "chosen_waypoint": [round(float(x), 4) for x in chosen_wp],
            "reason": reason,
        }
        log_path = os.path.join(self._log_dir, "..", "docs", "day6-route-log.json")
        log_path = os.path.normpath(log_path)
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        try:
            with open(log_path, encoding="utf-8") as f:
                log_data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            log_data = []
        log_data.append(log_entry)
        with open(log_path, "w", encoding="utf-8") as f:
            json.dump(log_data, f, indent=2)

    def _decide(self, oriented_state, dt):
        """Run PID position controller + SO(3) attitude inner loop.

        Outer loop (position):
            F_des = -(Kp @ ep) - (Kd @ ev) - (Ki @ ei) + [0, 0, m*g]

        Inner loop (attitude):
            e_R = 0.5 * vee(R_des^T R - R^T R_des)
            tau = -(Kr @ e_R) - (Kw @ e_w)

        Returns dict with thrust (scalar), torque (3D), and error vectors for logging.
        """
        position = oriented_state["position"]
        velocity = oriented_state["velocity"]
        rotation = oriented_state["rotation"]
        angular_velocity = oriented_state["angular_velocity"]
        target = oriented_state["target_position"]

        # --- Outer loop: position PID ---
        # Note: v_ref = 0 for Day 3 (hover/waypoints). Feedforward velocity
        # along path segments improves tracking but is deferred to post Day 3.
        ep = position - target
        ev = velocity  # v_ref = 0

        self._integral_error += ep * dt
        self._integral_error = np.clip(
            self._integral_error, -self._integral_limit, self._integral_limit
        )

        F_des = (
            -(self._Kp @ ep)
            - (self._Kd @ ev)
            - (self._Ki @ self._integral_error)
            + np.array([0.0, 0.0, self._mass * self._g])
        )

        # --- Inner loop: attitude from desired force direction ---
        R = rotation.as_matrix()
        Z_B = R[:, 2]  # Current body Z axis

        # Total thrust along body Z
        u_1 = float(F_des @ Z_B)

        # Desired body Z from force direction
        F_des_norm = np.linalg.norm(F_des)
        if F_des_norm < 1e-6:
            # Degenerate case: no force desired
            Z_b_des = np.array([0.0, 0.0, 1.0])
        else:
            Z_b_des = F_des / F_des_norm

        # Desired rotation: Z_b_des + yaw=0
        yaw_ref = 0.0
        X_c_des = np.array([np.cos(yaw_ref), np.sin(yaw_ref), 0.0])

        Z_b_cross_X_c = np.cross(Z_b_des, X_c_des)
        cross_norm = np.linalg.norm(Z_b_cross_X_c)
        if cross_norm < 1e-6:
            # Z_b_des is parallel to X_c_des — use fallback
            Y_b_des = np.array([0.0, 1.0, 0.0])
        else:
            Y_b_des = Z_b_cross_X_c / cross_norm

        X_b_des = np.cross(Y_b_des, Z_b_des)
        R_des = np.c_[X_b_des, Y_b_des, Z_b_des]

        # SO(3) rotation error
        e_R = 0.5 * self._vee((R_des.T @ R) - (R.T @ R_des))

        # Angular velocity error (w_des = 0 for hover/waypoints)
        e_w = angular_velocity

        # Torque command
        tau = -(self._Kr @ e_R) - (self._Kw @ e_w)

        return {
            "thrust": u_1,
            "torque": tau,
            "ep": ep,
            "ev": ev,
            "eR": e_R,
            "ew": e_w,
        }

    def _act(self, control_output):
        """Convert thrust + torque to rotor angular velocities via allocation matrix."""
        u_1 = control_output["thrust"]
        tau = control_output["torque"]

        if self._vehicle is not None:
            self._motor_references = self._vehicle.force_and_torques_to_velocities(
                u_1, tau
            )
        else:
            self._motor_references = [0.0, 0.0, 0.0, 0.0]

    @staticmethod
    def _vee(S):
        """Vee map: so(3) → R^3. Extracts vector from skew-symmetric matrix.

        Args:
            S: A 3x3 skew-symmetric matrix in so(3).

        Returns:
            np.ndarray: The corresponding 3D vector.
        """
        return np.array([-S[1, 2], S[0, 2], -S[0, 1]])

    # =========================================================================
    # Properties
    # =========================================================================

    @property
    def phase(self) -> OODAPhase:
        """Current OODA phase."""
        return self._phase

    @property
    def sim_time(self) -> float:
        """Current simulation time in seconds."""
        return self._sim_time
