"""Discover OmniGraph ROS 2 node types available in this Isaac Sim build."""

import os
import sys

# Same rclpy fix as starlink_standalone.py
_JAZZY_LIB = "/isaac-sim/exts/isaacsim.ros2.bridge/jazzy/lib"
_JAZZY_RCLPY = "/isaac-sim/exts/isaacsim.ros2.bridge/jazzy/rclpy"
if os.path.isdir(_JAZZY_LIB):
    ld_path = os.environ.get("LD_LIBRARY_PATH", "")
    if _JAZZY_LIB not in ld_path:
        os.environ["LD_LIBRARY_PATH"] = (
            f"{ld_path}:{_JAZZY_LIB}" if ld_path else _JAZZY_LIB
        )
    _sys_jazzy = "/opt/ros/jazzy/lib/python3.12/site-packages"
    if _sys_jazzy in os.environ.get("PYTHONPATH", ""):
        parts = os.environ["PYTHONPATH"].split(os.pathsep)
        os.environ["PYTHONPATH"] = os.pathsep.join(p for p in parts if p != _sys_jazzy)
    sys.path[:] = [p for p in sys.path if p != _sys_jazzy]
    if os.path.isdir(_JAZZY_RCLPY) and _JAZZY_RCLPY not in sys.path:
        sys.path.insert(0, _JAZZY_RCLPY)
    os.environ.setdefault("ROS_DISTRO", "jazzy")
    os.environ.setdefault("RMW_IMPLEMENTATION", "rmw_fastrtps_cpp")

from isaacsim import SimulationApp

app = SimulationApp({"headless": True})

import omni.graph.core as og

# Method 1: Try og.get_node_type with known Isaac Sim 5.1 ROS 2 node names
known_ros2_types = [
    "omni.isaac.ros2_bridge.ROS2PublishClock",
    "omni.isaac.ros2_bridge.ROS2PublishOdometry",
    "omni.isaac.ros2_bridge.ROS2PublishTransformTree",
    "omni.isaac.ros2_bridge.ROS2PublishImu",
    "omni.isaac.ros2_bridge.ROS2PublishImage",
    "omni.isaac.ros2_bridge.ROS2PublishLaserScan",
    "omni.isaac.ros2_bridge.ROS2PublishPointCloud",
    "omni.isaac.ros2_bridge.ROS2PublishJointState",
    "omni.isaac.ros2_bridge.ROS2SubscribeJointState",
    "omni.isaac.ros2_bridge.ROS2PublishSemanticLabels",
    "omni.isaac.ros2_bridge.ROS2Context",
    # isaacsim.ros2.bridge namespace (new naming)
    "isaacsim.ros2.bridge.ROS2PublishClock",
    "isaacsim.ros2.bridge.ROS2PublishOdometry",
    "isaacsim.ros2.bridge.ROS2PublishTransformTree",
    "isaacsim.ros2.bridge.ROS2PublishImu",
    "isaacsim.ros2.bridge.ROS2Context",
]

print("\n=== Checking known ROS 2 OmniGraph node types ===")
for name in known_ros2_types:
    nt = og.get_node_type(name)
    if nt and nt.is_valid():
        print(f"  FOUND: {name}")
    else:
        pass  # not found, skip silently

# Method 2: Search .ogn files on disk for definitive list
import glob

print("\n=== OGN files in ROS 2 bridge extension ===")
ogn_files = glob.glob("/isaac-sim/exts/isaacsim.ros2.bridge/**/*.ogn", recursive=True)
for f in sorted(ogn_files):
    print(f"  {f}")

app.close()
