# Day 2 — ROS 2 Bridge + Sensor Pipeline

**Date:** 2026-04-06
**Session:** Phase 1 (spawn fix) + Phase 2 (ROS 2 bridge) + Phase 3 (OmniGraph publishers)

## Prompts

1. **Day 2 kick-off:** Pasted Day 2 Agent Execution Plan with Phase 1-5 sequence
2. **Phase 1 spawn fix:** "Three fixes needed — `pegasus_interface._world = world`, OODABackend missing methods" (fixes were already on disk from Day 1 Docker patches)
3. **Phase 1 verification:** Ran headless 500 steps — drone spawns, falls to ground (PID tuning Day 3)
4. **Phase 2 bridge investigation:** Discovered bundled Jazzy rclpy at `/isaac-sim/exts/isaacsim.ros2.bridge/jazzy/`
5. **Phase 2 rclpy fix:** Multiple iterations to resolve Python 3.12/3.11 ABI mismatch
6. **Phase 2 ROS2Backend crash:** Disabled Pegasus ROS2Backend due to irrecoverable ABI crash
7. **Phase 3 node discovery:** Found OmniGraph node types via test file grep
8. **Phase 3 OmniGraph publishers:** Created clock, odometry, TF action graphs
9. **Phase 3 verification:** `ros2 topic echo /drone0/odom --once` confirmed live data

## Key Decisions

### Pegasus ROS2Backend Disabled
Pegasus's `ROS2Backend` triggers a C-level assertion failure when the system Jazzy `librcl_interfaces__rosidl_generator_py.so` (Python 3.12 ABI) is loaded instead of the bundled one. The `LD_LIBRARY_PATH` has system Jazzy paths before the bundled paths, and the dynamic linker picks the wrong `.so`. Fix requires rebuilding the Docker image without system Jazzy ROS 2 install, or building Pegasus's ROS2Backend against the bundled rclpy. Deferred — OmniGraph handles all publishing.

### Bundled rclpy Path Management
Isaac Sim 5.1.0 bundles both Humble and Jazzy rclpy at:
- `/isaac-sim/exts/isaacsim.ros2.bridge/humble/rclpy/`
- `/isaac-sim/exts/isaacsim.ros2.bridge/jazzy/rclpy/`

The script (`starlink_standalone.py`) prepends the bundled Jazzy rclpy to `sys.path` and strips the system Jazzy Python 3.12 path to prevent ABI crashes. Environment variables (`ROS_DISTRO`, `RMW_IMPLEMENTATION`, `LD_LIBRARY_PATH`) must be set before `/isaac-sim/python.sh` is invoked.

### OmniGraph Node Types (Isaac Sim 5.1.0)
Discovered via `grep` of extension test files (the `og.get_all_node_type_names()` API does not exist in this Kit version). Key node types used:
- `isaacsim.ros2.bridge.ROS2PublishClock`
- `isaacsim.ros2.bridge.ROS2PublishOdometry`
- `isaacsim.ros2.bridge.ROS2PublishTransformTree`
- `isaacsim.core.nodes.IsaacComputeOdometry`
- `isaacsim.core.nodes.IsaacReadSimulationTime`

## Files Modified

| File | Changes |
|------|---------|
| `scripts/starlink_standalone.py` | rclpy path fix, disabled Pegasus ROS2Backend, added OmniGraph publishers |
| `docker-compose.yml` | Added `ROS_DISTRO=jazzy`, `DISPLAY=${DISPLAY}` |
| `config/topics.yaml` | Updated with verified topic names and status |
| `docs/day2-telemetry-check.md` | New — verification results |
| `docs/prompt-log/day2-ros2-bridge.md` | New — this file |
| `thermalsight_ooda/ooda_backend.py` | No changes needed (fixes already present from Day 1) |

## Blockers Resolved

1. **rclpy import failure** — system Jazzy is Python 3.12, Isaac Sim is Python 3.11. Fixed by using bundled rclpy.
2. **ABI crash** — mixed system/bundled `librcl_interfaces` shared libraries. Fixed by disabling Pegasus ROS2Backend.
3. **OmniGraph API discovery** — `og.get_all_node_type_names()` doesn't exist in Kit 107.3. Worked around via test file grep.
4. **ROS2Backend constructor** — `namespace` is a config dict key, not a keyword arg. Fixed call signature.

## Day 2 Deliverables Status

- [x] Drone spawn bug fixed — drone exists in scene
- [ ] Drone visible in Isaac Sim GUI viewport (Phase 4 — deferred, time-constrained)
- [x] `isaacsim.ros2.bridge` extension loads, rclpy loaded
- [x] OmniGraph sensor publishers created programmatically
- [x] `ros2 topic list` shows `/clock`, `/drone0/odom`, `/tf`
- [x] `ros2 topic echo /drone0/odom --once` returns live data
- [x] `config/topics.yaml` updated with verified topic names
- [x] `docs/day2-telemetry-check.md` created
- [x] Git commit: `ece711b` — "Day 2: ROS 2 Jazzy bridge + sensor pipeline verified"
