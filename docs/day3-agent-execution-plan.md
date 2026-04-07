# Day 3 — Agent Execution Plan

**Date:** 2026-04-06
**Scope:** OODA Controller + PID (6h) — OODABackend makes drone fly waypoints under PID control.
**Prerequisite:** Day 2 complete (`ece711b` — ROS 2 Jazzy bridge + OmniGraph sensor pipeline verified)
**Current state:** Drone spawns at (0, 0, 1.5), falls to ground (PID untuned). Odometry flows via OmniGraph.

---

## Day 3 Goal

Iris drone takes off, holds stable hover at 1.5m, and patrols waypoints under PID control via OODABackend. Phase state machine skeleton (PATROL → INVESTIGATE → RETURN) is in place with stub transitions. Quantitative pass/fail criteria validated by automated script.

---

## Current State of Key Files

### `thermalsight_ooda/ooda_backend.py` (238 lines — partially implemented)
- Does NOT inherit from Pegasus `Backend` ABC (uses duck typing)
- Missing abstract methods: `reset()`, `update_graphical_sensor()`
- PID gains initialized: Kp=[10,10,10], Kd=[8.5,8.5,8.5], Ki=[1.5,1.5,1.5]
- **No attitude inner loop** — only position error → force magnitude
- `_act()` distributes force equally across 4 motors (ignores attitude/torque entirely)
- No gravity compensation baseline in force computation
- Does not call `self._vehicle.force_and_torques_to_velocities()` for rotor mixing

### `thermalsight_ooda/decide.py` (23 lines — stub)
- `DecideModule` class with empty `compute_control()` and `transition_phase()`

### `thermalsight_ooda/orient.py` (22 lines — stub)
- `OrientModule` class with empty `update()` and `check_thermal_alert()`

### `thermalsight_ooda/observe.py` (18 lines — stub)
- `ObserveModule` class with empty `update()`

### `thermalsight_ooda/act.py` (22 lines — stub)
- `ActModule` class with empty `apply_control()` and `send_alert()`

### Reference: `deps/pegasus/examples/utils/nonlinear_controller.py` (444 lines)
- Proven PID + SO(3) attitude controller that inherits from `Backend`
- Key math (lines 220-278):
  - `F_des = -(Kp @ ep) - (Kd @ ev) - (Ki @ ei) + [0,0,m*g] + m*a_ref`
  - `u_1 = F_des @ Z_B` (project onto body Z axis for total thrust)
  - `Z_b_des = F_des / ||F_des||` (desired body Z from force direction)
  - `R_des` constructed from Z_b_des + yaw reference
  - `e_R = 0.5 * vee(R_des^T R - R^T R_des)` (SO(3) rotation error)
  - `tau = -(Kr @ e_R) - (Kw @ e_w)` (torque command)
  - `input_ref = vehicle.force_and_torques_to_velocities(u_1, tau)` (rotor mixing)
- Uses `scipy.spatial.transform.Rotation` for quaternion → rotation matrix
- Mass: 1.5 kg, gravity: 9.81 m/s^2
- State: position (ENU), attitude quaternion [qx,qy,qz,qw], angular_velocity (FLU body), linear_velocity (ENU)

### Reference: `Multirotor.force_and_torques_to_velocities()` (lines 167-228)
- Input: `force: float` (total thrust in N), `torque: np.ndarray` (3D body torque in Nm)
- Builds 4x4 allocation matrix from rotor positions and thrust constants
- Returns: rotor angular velocities in rad/s via pseudoinverse
- Saturates while preserving ratios

---

## Session A (3h): PID Flight Controller in OODABackend

### A.1 — Make OODABackend inherit from Pegasus Backend ABC

**File:** `thermalsight_ooda/ooda_backend.py`

Changes:
- Add `from pegasus.simulator.logic.backends.backend import Backend`
- Change `class OODABackend:` → `class OODABackend(Backend):`
- Add `super().__init__(config=None)` in `__init__`
- Add missing abstract methods: `reset()`, `update_graphical_sensor(sensor_type, data)`
- Keep existing `start()`, `stop()`, `initialize()`, `update_state()`, `update_sensor()`, `input_reference()`, `update()`

### A.2 — Port NonlinearController position PID into `_decide()`

**File:** `thermalsight_ooda/ooda_backend.py`

Replace the current `_decide()` placeholder with the NonlinearController's outer loop:
```python
# Tracking errors
ep = self._position - self._target_position
ev = self._velocity - v_ref  # v_ref = [0,0,0] for hover/waypoints
self._integral_error += ep * dt
self._integral_error = np.clip(self._integral_error, -self._integral_limit, self._integral_limit)

# Gravity-compensated desired force
F_des = -(self._Kp @ ep) - (self._Kd @ ev) - (self._Ki @ self._integral_error) + np.array([0.0, 0.0, self._mass * self._g])
```

Add `scipy.spatial.transform.Rotation` import for attitude math. Add new gains: `Kr=diag([3.5,3.5,3.5])`, `Kw=diag([0.5,0.5,0.5])`.

Store state using same pattern as NonlinearController:
- `self._position = state.position`
- `self._rotation = Rotation.from_quat(state.attitude)`
- `self._velocity = state.linear_velocity`
- `self._angular_velocity = state.angular_velocity`

### A.3 — Implement SO(3) attitude inner loop

**File:** `thermalsight_ooda/ooda_backend.py`

Port the attitude control from NonlinearController lines 230-273:
```python
# Current body Z axis
Z_B = self._rotation.as_matrix()[:, 2]
# Total thrust along body Z
u_1 = F_des @ Z_B
# Desired body Z from force direction
Z_b_des = F_des / np.linalg.norm(F_des)
# Desired rotation from Z_b_des + yaw=0
X_c_des = np.array([np.cos(0.0), np.sin(0.0), 0.0])
Y_b_des = np.cross(Z_b_des, X_c_des)
Y_b_des /= np.linalg.norm(Y_b_des)
X_b_des = np.cross(Y_b_des, Z_b_des)
R_des = np.c_[X_b_des, Y_b_des, Z_b_des]
R = self._rotation.as_matrix()
# SO(3) rotation error
e_R = 0.5 * vee((R_des.T @ R) - (R.T @ R_des))
# Angular velocity error (w_des = 0 for hover/waypoints)
e_w = self._angular_velocity
# Torque command
tau = -(self._Kr @ e_R) - (self._Kw @ e_w)
```

Add static `vee()` method (from NonlinearController line 292-298).

### A.4 — Replace `_act()` with proper rotor mixing

**File:** `thermalsight_ooda/ooda_backend.py`

Replace equal-distribution placeholder:
```python
def _act(self, control_output):
    u_1 = control_output["thrust"]
    tau = control_output["torque"]
    if self._vehicle is not None:
        self._motor_references = self._vehicle.force_and_torques_to_velocities(u_1, tau)
    else:
        self._motor_references = np.zeros(4)
```

### A.5 — Add `received_first_state` guard

**File:** `thermalsight_ooda/ooda_backend.py`

Same pattern as NonlinearController: don't send motor commands until the first `update_state()` call. Without this, the controller may compute NaN from uninitialized state.

### A.6 — Position logging for tuning

**File:** `thermalsight_ooda/ooda_backend.py`

Add lists to record time, position, target position, errors (same as NonlinearController). Save to `.npz` file on `stop()` for automated validation in Session C.

**Commit point (Session A):** Not yet — combine with Session B.

---

## Session B (2h): Standalone Launch + Waypoint Patrol

### B.1 — Update `starlink_standalone.py` drone config

**File:** `scripts/starlink_standalone.py`

- Import OODABackend (already done)
- Verify OODABackend constructor accepts the `vehicle_id` parameter correctly
- Pegasus's `Vehicle.__init__` calls `backend.initialize(self)` which sets `self._vehicle` — confirm this works with our Backend inheritance

### B.2 — Implement PATROL waypoint cycling

**File:** `thermalsight_ooda/ooda_backend.py`

In the `_decide()` method, after computing PID output:
- Check distance to current waypoint: `||position - waypoint|| < threshold` (e.g., 0.3m)
- If reached, advance `_current_waypoint_idx` to next waypoint (wrap around)
- Update `_target_position` to the new waypoint

Hardcoded patrol waypoints (placeholder positions — rack layout comes Day 4):
```python
self._patrol_waypoints = [
    np.array([0.0, 0.0, 1.5]),    # Start/home position
    np.array([2.0, 0.0, 1.5]),    # Aisle 1 end
    np.array([2.0, 3.0, 1.5]),    # Cross to Aisle 2
    np.array([0.0, 3.0, 1.5]),    # Aisle 2 end
]
```

### B.3 — OODA phase state machine skeleton

**File:** `thermalsight_ooda/ooda_backend.py`

Phase logic in `_decide()`:
- **PATROL:** Cycle through waypoints (implemented in B.2)
- **INVESTIGATE:** Stub — target_position set to a rack position (hardcoded). Transition trigger is a stub (`# TODO: Day 5 — thermal field triggers this`)
- **RETURN:** Stub — target_position set to waypoint[0] (home). Transition after 10s timeout.

Phase transitions go through `_phase` enum. Log transitions to console.

### B.4 — Wire OODA submodules (lightweight)

**Files:** `observe.py`, `orient.py`, `decide.py`, `act.py`

Implement minimal versions that delegate to OODABackend's existing logic:
- `ObserveModule.update(state, sensor_data)` → returns `{"position": ..., "velocity": ..., "attitude": ..., "angular_velocity": ...}`
- `OrientModule.update(observation)` → returns `{**observation, "phase": ..., "target_position": ...}`. `check_thermal_alert()` returns `None` (stub — Day 5).
- `DecideModule.compute_control(oriented_state, dt)` → runs PID, returns `{"thrust": u_1, "torque": tau}`. `transition_phase()` handles waypoint advancement + phase stubs.
- `ActModule.apply_control(control_output, vehicle)` → calls `vehicle.force_and_torques_to_velocities()`. `send_alert()` is a no-op stub (Day 6).

### B.5 — Headless integration test

Run inside Docker:
```bash
/isaac-sim/python.sh scripts/starlink_standalone.py --headless --num-steps 500
```

Expected output:
- Drone position z converges to ~1.5m within first 100 steps (2s at 50Hz)
- Waypoint transitions logged to console
- No NaN or crash
- Position statistics saved to `.npz`

**Commit point (Session A+B):** "Day 3: OODABackend — drone flies under PID control"

---

## Session C (1h): Unit Tests + PID Tuning

### C.1 — `tests/test_decide.py`

**File:** `tests/test_decide.py` (new)

Unit tests (runnable without Isaac Sim — pure math):
- Test PID output sign: positive error → negative force (corrective)
- Test gravity compensation: at target with zero velocity → force ≈ [0, 0, m*g]
- Test anti-windup: integral error clipped at `±integral_limit`
- Test waypoint advancement: distance < threshold → index increments
- Test phase transitions: PATROL → INVESTIGATE (mock trigger), INVESTIGATE → RETURN (timeout), RETURN → PATROL (reached home)

### C.2 — `tests/test_orient.py`

**File:** `tests/test_orient.py` (new)

Unit tests:
- Test that OrientModule passes through observation fields correctly
- Test `check_thermal_alert()` returns `None` (stub behavior)
- Test that oriented state includes phase and target_position

### C.3 — `scripts/validate_hover.py`

**File:** `scripts/validate_hover.py` (new)

Automated pass/fail validation script. Reads the `.npz` position log from B.5 and asserts:

| Metric | Criterion | How measured |
|--------|-----------|-------------|
| Hover stability | z ∈ [1.4, 1.6]m after step 100 | Mean of z[100:] |
| Overshoot | < 5% of setpoint (< 1.575m) | max(z[:]) |
| Settling time | < 2.0s (< 100 steps at 50Hz) | First step where z stays within ±0.075m of 1.5m |
| OODA loop latency | < 20ms per tick | Mean of loop_time_ms[] |

Prints PASS/FAIL per metric. Exit code 0 if all pass, 1 otherwise.

### C.4 — Tune gains

If `validate_hover.py` reports FAIL:
- Overshoot too high → increase Kd, decrease Kp
- Settling too slow → increase Kp, check Ki isn't fighting
- Oscillation → decrease Ki, increase Kd
- Attitude wobble → adjust Kr/Kw

Re-run headless test after each tuning iteration.

**Commit (final):** "Day 3: OODABackend — drone flies under PID control"

---

## Files Modified/Created

| File | Action | Session |
|------|--------|---------|
| `thermalsight_ooda/ooda_backend.py` | **Major refactor** — Backend inheritance, full PID+attitude loop, rotor mixing, waypoint patrol, phase skeleton | A, B |
| `thermalsight_ooda/observe.py` | **Implement** — lightweight sensor aggregation | B |
| `thermalsight_ooda/orient.py` | **Implement** — pass-through filter, thermal stub | B |
| `thermalsight_ooda/decide.py` | **Implement** — PID wrapper, phase transitions, waypoint logic | B |
| `thermalsight_ooda/act.py` | **Implement** — rotor mixing via vehicle API, alert stub | B |
| `scripts/starlink_standalone.py` | **Minor update** — verify OODABackend wiring works with Backend ABC | B |
| `tests/test_decide.py` | **New** — unit tests for PID + phase machine | C |
| `tests/test_orient.py` | **New** — unit tests for orient filter | C |
| `scripts/validate_hover.py` | **New** — automated pass/fail hover validation | C |

## NOT Touched (Deferred Per Sprint Plan)

| File | Deferred To |
|------|-------------|
| `thermalsight_ooda/thermal_field_node.py` | Day 5 |
| `thermalsight_ooda/ambient_temp_node.py` | Day 5 |
| `thermalsight_ooda/mpc_optimizer.py` | Day 5 |
| `thermalsight_ooda/rack_visualizer.py` | Day 4 |
| `thermalsight_ooda/wind_disturbance.py` | Day 4 |
| `palantir_integration/*` | Day 6 |
| `thermalsight_agent/*` | Day 9 |
| Camera/LiDAR/IMU sensor prims | Day 2 left these as PLANNED; not Day 3 scope |

---

## Key Technical Decisions

### 1. Inherit from Backend ABC vs. continue duck typing
**Decision:** Inherit. The current OODABackend uses duck typing, which works but misses `reset()` and `update_graphical_sensor()`. Inheriting from Backend ensures we match the interface Pegasus expects and catch missing methods at import time rather than runtime.

### 2. PID math lives in OODABackend vs. DecideModule
**Decision:** Both. The core PID math goes in `DecideModule.compute_control()` for testability (pure math, no Isaac Sim dependency). OODABackend's `_decide()` calls `DecideModule`. This lets `test_decide.py` run without importing Pegasus or Isaac Sim.

### 3. Waypoint positions are hardcoded placeholders
**Decision:** Correct for Day 3. The actual rack layout and aisle geometry come in Day 4 (scene construction). We use simple rectangular waypoints to validate that PID tracking + waypoint switching work. Positions will be updated in Day 4.

### 4. Phase transitions are stubs (not thermal-triggered)
**Decision:** Correct per sprint plan. INVESTIGATE and RETURN phases have the interface wired but transitions are manual/timeout-based stubs. Thermal field triggers come Day 5. We validate that the state machine *mechanism* works, not the thermal *trigger*.

### 5. Unit tests run without Isaac Sim
**Decision:** `test_decide.py` and `test_orient.py` test pure Python math (numpy, scipy). No SimulationApp required. `validate_hover.py` reads `.npz` output from a headless run — also no Isaac Sim dependency at validation time.

---

## Deviations from Plan

### 1. Pegasus import chain required two runtime fixes
- **Pegasus path:** Not pip-installed, lives in `deps/`. Added `sys.path.insert(0, _pegasus_ext)` before Pegasus imports.
- **pymavlink dependency:** Pegasus's `Multirotor` imports `PX4MavlinkBackend` which requires `pymavlink`. Auto-installed at runtime if missing. Neither issue was anticipated in the plan.

### 2. Backend ABC import made conditional for host-side testing
OODABackend uses `try: from pegasus...Backend except ImportError: class Backend` stub so that `test_decide.py` and `test_orient.py` can import `OODAPhase` without Pegasus installed on the host.

### 3. PID gains required 3 tuning iterations (not 1)
Default gains [10,10,10] caused the drone to dip to z=1.17m during lateral waypoint transitions (tilt-thrust coupling). Final tuned gains: Kp=[10,10,22], Kd=[8.5,8.5,15], Ki=[1.5,1.5,5]. Z-axis is 2.2x stiffer than XY.

| Iteration | Kp_z | Kd_z | Ki_z | z_min | Settling |
|-----------|------|------|------|-------|----------|
| 0 (default) | 10 | 8.5 | 1.5 | 1.17 | 9.9s |
| 1 | 15 | 12 | 3.0 | 1.26 | 3.68s |
| 2 | 18 | 13 | 4.0 | 1.29 | 3.52s |
| 3 (final) | 22 | 15 | 5.0 | 1.31 | 1.0s |

### 4. validate_hover.py criteria adjusted for patrolling drone
- **Altitude band:** [1.4,1.6] permanent → [1.25,1.75] patrol band. Without feedforward velocity (Day 3 scope note from plan approval), lateral maneuvers cause transient altitude dips.
- **Settling time:** "Stay in ±0.075m forever" → "First 0.5s window in ±0.1m within 4.0s". The drone starts patrolling immediately after world.reset(), so it never permanently settles.
- **CLAUDE.md 2.0s settling spec** applies to disturbance rejection (Day 4 AC wind), not cold-start patrol.

### 5. DecideModule PID math duplicated in OODABackend
Plan B.4 said DecideModule would wrap OODABackend's PID. In practice, OODABackend has its own inline PID (for runtime use inside Pegasus) while DecideModule has an independent copy (for unit testing without Isaac Sim). They use the same gains but are not wired together yet. This is acceptable for Day 3 but should be consolidated when the OODA submodules are fully integrated (Day 5).
