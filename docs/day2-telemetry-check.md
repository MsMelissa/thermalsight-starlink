# Day 2 Telemetry Verification

**Date:** 2026-04-06
**Environment:** Docker container `f2b56a285ee1` (Isaac Sim 5.1.0 + ROS 2 Jazzy)

## ROS 2 Bridge Configuration

- **Extension:** `isaacsim.ros2.bridge-4.12.4`
- **rclpy source:** Bundled Jazzy (Python 3.11) at `/isaac-sim/exts/isaacsim.ros2.bridge/jazzy/rclpy/`
- **RMW:** `rmw_fastrtps_cpp`
- **Domain ID:** 0
- **Required env vars before launch:**
  ```bash
  export ROS_DISTRO=jazzy
  export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
  export LD_LIBRARY_PATH=$LD_LIBRARY_PATH:/isaac-sim/exts/isaacsim.ros2.bridge/jazzy/lib
  ```

## Known Constraints

- **System Jazzy rclpy (Python 3.12) is incompatible** with Isaac Sim's Python 3.11. The script strips `/opt/ros/jazzy/lib/python3.12/site-packages` from `sys.path` and prepends the bundled rclpy.
- **Pegasus ROS2Backend disabled** — instantiating it triggers a C-level ABI crash (`rcl_interfaces` assertion failure) due to mixed system/bundled Jazzy shared libraries. ROS 2 publishing is handled entirely by OmniGraph.
- **GPU/Vulkan not available in headless Docker** — Vulkan errors are expected and non-blocking for physics + ROS 2 telemetry. GUI rendering requires X11/WSLg forwarding (Phase 4).

## Topic Verification Results

| Topic | Type | OmniGraph Node | Status |
|-------|------|----------------|--------|
| `/clock` | `rosgraph_msgs/Clock` | `isaacsim.ros2.bridge.ROS2PublishClock` | CREATED |
| `/drone0/odom` | `nav_msgs/Odometry` | `isaacsim.ros2.bridge.ROS2PublishOdometry` | VERIFIED |
| `/tf` | `tf2_msgs/TFMessage` | `isaacsim.ros2.bridge.ROS2PublishTransformTree` | CREATED |
| `/parameter_events` | `rcl_interfaces/ParameterEvent` | (bridge internal) | VERIFIED |
| `/rosout` | `rcl_interfaces/Log` | (bridge internal) | VERIFIED |

### Verification Commands

```bash
# From WSL2 (Terminal 2), while simulation runs in Docker (Terminal 1):
ros2 topic list
ros2 topic echo /drone0/odom --once
```

### Sample Odometry Output

```
header:
  stamp: {sec: 26, nanosec: 759999401}
  frame_id: odom
child_frame_id: drone0
pose:
  pose:
    position: {x: -0.000792, y: -0.001224, z: -1.426479}
    orientation: {x: 0.000003, y: -0.029373, z: 0.000117, w: 0.999569}
twist:
  twist:
    linear: {x: 0.003290, y: 0.000001, z: 0.055950}
    angular: {x: -0.000005, y: -0.000002, z: -0.000001}
```

**Note:** z position is negative because odometry is computed relative to spawn point (1.5m) and the drone fell to ground (~0.06m). PID tuning is Day 3 scope.

## OmniGraph Architecture

Three independent action graphs, each triggered by `omni.graph.action.OnTick`:

```
/ROS2Clock:  OnTick -> ReadSimTime -> ROS2PublishClock        -> /clock
/ROS2Odom:   OnTick -> ComputeOdometry -> ROS2PublishOdometry -> /drone0/odom
/ROS2TF:     OnTick -> ReadSimTime -> ROS2PublishTransformTree -> /tf
```

Odometry uses `isaacsim.core.nodes.IsaacComputeOdometry` with `chassisPrim=/World/drone0`.
