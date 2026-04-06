"""OODABackend — Pegasus Backend subclass implementing the OODA decision loop.

Extends Pegasus Simulator's Backend class to inject Observe-Orient-Decide-Act
logic into the Isaac Sim physics loop. Handles phase transitions between
PATROL, INVESTIGATE, and RETURN states. Runs at physics step frequency (~50Hz).

The Backend receives vehicle state from Pegasus at each physics step and returns
motor commands (rotor speeds) back to the thrust model.

Architecture:
    Pegasus Multirotor
      └── OODABackend (this class)
            ├── ObserveModule  → aggregates sensor data
            ├── OrientModule   → fuses state + thermal context
            ├── DecideModule   → PID controller + phase machine
            └── ActModule      → motor commands + alert dispatch

Import:
    from pegasus.simulator.logic.backends.backend import Backend
"""

from enum import Enum

import numpy as np


class OODAPhase(Enum):
    """OODA state machine phases."""

    PATROL = "PATROL"
    INVESTIGATE = "INVESTIGATE"
    RETURN = "RETURN"


class OODABackend:
    """Pegasus Backend that implements the full OODA loop for a single drone.

    Extends pegasus.simulator.logic.backends.backend.Backend.
    Will inherit from Backend once Pegasus is installed (Day 1 Session B).

    Methods match the Pegasus Backend interface:
        - update_state(state)     → called each physics step with vehicle state
        - update_sensor(sensor_type, data) → called when sensor produces data
        - input_reference()       → return motor speed references to thrust model
        - update(dt)              → main OODA loop tick each physics step
    """

    def __init__(self, vehicle_id: int = 0):
        # Vehicle reference (set by Pegasus when backend is attached)
        self._vehicle = None
        self._vehicle_id = vehicle_id

        # OODA phase state machine
        self._phase = OODAPhase.PATROL
        self._phase_start_time = 0.0
        self._sim_time = 0.0

        # Latest state from Pegasus (position, velocity, attitude)
        self._state = None

        # Latest sensor data cache
        self._sensor_data = {}

        # PID controller state
        # Initial gains from CLAUDE.md: Kp=[10,10,10], Kd=[8.5,8.5,8.5], Ki=[1.5,1.5,1.5]
        self._kp = np.array([10.0, 10.0, 10.0])
        self._kd = np.array([8.5, 8.5, 8.5])
        self._ki = np.array([1.5, 1.5, 1.5])
        self._integral_error = np.zeros(3)
        self._prev_error = np.zeros(3)
        self._integral_limit = 5.0  # Anti-windup clamp

        # Target waypoint (set by patrol pattern or investigate command)
        self._target_position = np.array([0.0, 0.0, 1.5])

        # Patrol waypoints for Aisle 1 (configured in Day 4)
        self._patrol_waypoints = [
            np.array([0.0, 0.0, 1.5]),
        ]
        self._current_waypoint_idx = 0

        # Motor command output (4 rotors for Iris quadcopter)
        self._motor_references = np.zeros(4)

        # Timing
        self._ooda_loop_start_ns = 0

    def start(self):
        """Called by Pegasus when simulation starts."""
        pass

    def stop(self):
        """Called by Pegasus when simulation stops."""
        pass

    def initialize(self, vehicle):
        """Called by Pegasus Vehicle.__init__ to register the vehicle reference."""
        self._vehicle = vehicle

    @property
    def vehicle(self):
        """Get the Pegasus vehicle reference."""
        return self._vehicle

    @vehicle.setter
    def vehicle(self, vehicle):
        """Set by Pegasus when this backend is attached to a Multirotor."""
        self._vehicle = vehicle

    @property
    def phase(self) -> OODAPhase:
        """Current OODA phase."""
        return self._phase

    # =========================================================================
    # Pegasus Backend Interface Methods
    # =========================================================================

    def update_state(self, state):
        """Observe: receive vehicle state from Pegasus at each physics step.

        Args:
            state: Pegasus State object with:
                - position (np.ndarray): [x, y, z] world frame
                - attitude (np.ndarray): quaternion [qw, qx, qy, qz]
                - linear_velocity (np.ndarray): [vx, vy, vz] world frame
                - linear_body_velocity (np.ndarray): [u, v, w] body frame
                - angular_velocity (np.ndarray): [p, q, r] body frame
        """
        self._state = state

    def update_sensor(self, sensor_type: str, data):
        """Observe: receive sensor data (IMU, barometer, GPS, magnetometer).

        Args:
            sensor_type: Sensor name ("imu", "gps", "barometer", "magnetometer")
            data: Sensor-specific data dictionary
        """
        self._sensor_data[sensor_type] = data

    def input_reference(self):
        """Act: return motor speed references to Pegasus thrust model.

        Returns:
            np.ndarray: Motor speed references for 4 rotors [m0, m1, m2, m3]
        """
        return self._motor_references

    def update(self, dt: float):
        """Main OODA loop — called every physics step (~50Hz) by Pegasus.

        This is where the full Observe-Orient-Decide-Act cycle executes.
        Budget: < 20ms total (success criterion from CLAUDE.md).

        Args:
            dt: Simulation time step in seconds (0.02s at 50Hz)
        """
        import time

        self._ooda_loop_start_ns = time.perf_counter_ns()
        self._sim_time += dt

        if self._state is None:
            return

        # --- OBSERVE ---
        observation = self._observe()

        # --- ORIENT ---
        oriented_state = self._orient(observation)

        # --- DECIDE ---
        control_output = self._decide(oriented_state, dt)

        # --- ACT ---
        self._act(control_output)

        # Measure loop latency
        elapsed_ns = time.perf_counter_ns() - self._ooda_loop_start_ns
        elapsed_ms = elapsed_ns / 1_000_000
        if elapsed_ms > 20.0:
            pass  # TODO: log warning if OODA loop exceeds 20ms budget

    # =========================================================================
    # OODA Internal Methods (implemented in Day 3)
    # =========================================================================

    def _observe(self):
        """Aggregate sensor data into structured observation."""
        # Placeholder — delegates to ObserveModule in Day 3
        return {
            "position": getattr(self._state, "position", np.zeros(3)),
            "velocity": getattr(self._state, "linear_velocity", np.zeros(3)),
            "attitude": getattr(self._state, "attitude", np.array([0, 0, 0, 1])),
            "sensors": self._sensor_data.copy(),
        }

    def _orient(self, observation):
        """Fuse observation with thermal context."""
        # Placeholder — delegates to OrientModule in Day 3
        return {
            **observation,
            "phase": self._phase,
            "target_position": self._target_position,
        }

    def _decide(self, oriented_state, dt):
        """Run PID controller and phase state machine."""
        # Placeholder — delegates to DecideModule in Day 3
        # For now: simple PID position controller for hover/patrol
        position = oriented_state["position"]
        target = oriented_state["target_position"]

        error = target - position
        self._integral_error += error * dt
        # Anti-windup clamp
        self._integral_error = np.clip(
            self._integral_error, -self._integral_limit, self._integral_limit
        )
        derivative = (error - self._prev_error) / max(dt, 1e-6)
        self._prev_error = error

        # PID output (force command in world frame)
        force = (
            self._kp * error + self._ki * self._integral_error + self._kd * derivative
        )

        return {"force": force, "torque": np.zeros(3)}

    def _act(self, control_output):
        """Convert force/torque to motor references."""
        # Placeholder — proper rotor mixing in Day 3
        # For now: distribute force equally across 4 motors
        force_magnitude = np.linalg.norm(control_output["force"])
        # Hover thrust per motor (approximate)
        hover_thrust = 9.81 * 1.5 / 4.0  # mass ~1.5kg, 4 rotors
        self._motor_references = np.full(4, hover_thrust + force_magnitude / 4.0)
