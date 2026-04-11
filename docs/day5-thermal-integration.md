# Day 5: Thermal Field + MPC Optimizer + OODA Loop Validation

## Thermal Model

### ThermalFieldNode (thermalsight_ooda/thermal_field_node.py)
- 12 independent stochastic rack thermal models
- Each rack: base temperature + random walk + drift term
- rack_11 ("hot rack"): drift coefficient biased upward, reaches anomaly (>85C) at ~45s
- Seeded RNG (seed=42) for reproducible demo behavior
- 1Hz update rate (called every 50 physics steps)

### AmbientTempNode (thermalsight_ooda/ambient_temp_node.py)
- Sinusoidal exterior temperature centered at 95F, amplitude 8F
- is_extreme_heat() returns True when temp > 100F
- When extreme: 1.3x cooling multiplier applied to all racks
- Couples outdoor weather to indoor thermal behavior

### ThermalMPCOptimizer (thermalsight_ooda/mpc_optimizer.py)
- Analytical (closed-form) cooling action computation — not iterative solver
- Computes optimal cooling boost given current temp, target temp (75C), and max boost (2.0x)
- Cost function: J = (T - T_target)^2 — reported in console during INVESTIGATE
- Dispatched when drone enters INVESTIGATE phase for a specific rack
- Output: cooling boost multiplier (1.0x to 2.0x) applied to rack's thermal model

### DataCenterMetrics (thermalsight_ooda/datacenter_metrics.py)
- PUE (Power Usage Effectiveness): 1.15-1.18 range during simulation
- GPU utilization ramp: 40% → 100% over first 60s, then steady-state

## OODA Phase Transitions (Validated)

```
PATROL → INVESTIGATE: rack_11 temp > 85C (anomaly threshold)
  - MPC optimizer fires: computes cooling boost (1.6x-1.8x)
  - Drone flies to investigate position (1.0m offset from rack face)
  - Investigate approach direction: Row A from +X, Row B from -X, Row C from -X
INVESTIGATE → RETURN: dwell complete (3s at target) or timeout (15s)
RETURN → PATROL: drone reaches home waypoint (WP0)
PATROL resumes: waypoint index resets to 0
```

## Patrol Waypoints
- WP0: [1.035, -1.8, 1.5] — Aisle 1 start
- WP1: [1.035, +1.8, 1.5] — Aisle 1 end
- WP2: [3.105, +1.8, 1.5] — Aisle 2 end
- WP3: [3.105, -1.8, 1.5] — Aisle 2 start
- Y=+-1.8 provides 0.6m clearance past rack edges at Y=+-1.2
- Cross-aisle segments at Y=+-1.8 avoid rack collision zones

## PDU Rotation Fix
- PDU USD asset authored lying flat (long axis horizontal)
- Applied rotateX=-90 to stand PDUs upright at row ends
- Removed instanceable flag (per feedback_instanceable_materials.md)
- PDU_01 at (0, 1.5, 0) — Row A end
- PDU_02 at (4.14, -1.5, 0) — Row C end

## Dual-Runtime Validation

### Docker Headless (starlink_standalone.py)
- Runs in Docker container with Isaac Sim 5.1.0 headless mode
- ROS 2 Jazzy bridge active for telemetry
- Used for development, unit testing, CI
- Cannot render GUI (Vulkan limitation in WSL2 Docker)

### Windows Visual (starlink_windows.py)
- Runs on Windows with Isaac Sim 5.1.0 GUI
- No ROS 2 (Windows bundles Humble, bridge fails — harmless)
- Code synced from WSL2 via robocopy (scripts/sync_to_windows.bat)
- Scene uses datacenter_v1_win.usda (Windows asset paths)
- YAML files opened with encoding="utf-8" (Windows cp1252 incompatibility)

### Validated (Visual + Headless)
- Drone patrol through both aisles at 1.5m altitude
- OODA phase transitions: PATROL → INVESTIGATE → RETURN → PATROL
- Thermal anomaly detection: rack_11 triggers at ~45s (86C)
- MPC cooling actions: boost 1.6x-1.8x during INVESTIGATE
- Ambient temperature coupling: 1.3x cooling when exterior > 100F
- RackVisualizer: thermal materials bound to all 12 racks
- PUE metrics: 1.15-1.18 range
- Flight log saving to configurable path

### NOT YET Validated (Deferred to Day 6)
- Rack collision: drone currently flies through rack meshes (see CLAUDE.md Day 5 Discoveries)
- Row A visual alignment: visual gap between Row A and Row B is narrower than Row B-C gap (rack mesh origin offset)

## Test Results
- 49/49 unit tests pass (test_decide.py, test_orient.py, test_wind_disturbance.py, test_thermal_field.py, test_mpc.py, test_ambient.py)
