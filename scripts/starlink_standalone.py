"""starlink_standalone.py — Main Isaac Sim standalone launcher for Project Starlink.

Loads the warehouse scene, spawns a single Iris drone with OODABackend + ROS2Backend,
and starts the simulation loop. This is the primary entry point.

Usage (inside Docker container or Isaac Sim Python env):
    python scripts/starlink_standalone.py
    # or with isaac_run wrapper:
    isaac_run scripts/starlink_standalone.py

Environment:
    Isaac Sim 5.1.0 | Pegasus v5.1.0 | ROS 2 Jazzy (bundled rclpy) | Python 3.11
"""

import argparse
import os
import sys

# ==============================================================================
# ROS 2 Bridge: Isaac Sim bundles Jazzy rclpy (Python 3.11) at this path.
# LD_LIBRARY_PATH must include the bundled libs BEFORE SimulationApp loads
# the isaacsim.ros2.bridge extension, because the dynamic linker caches
# search paths at process startup / first dlopen.
# ==============================================================================
_JAZZY_LIB = "/isaac-sim/exts/isaacsim.ros2.bridge/jazzy/lib"
_JAZZY_RCLPY = "/isaac-sim/exts/isaacsim.ros2.bridge/jazzy/rclpy"
if os.path.isdir(_JAZZY_LIB):
    ld_path = os.environ.get("LD_LIBRARY_PATH", "")
    if _JAZZY_LIB not in ld_path:
        os.environ["LD_LIBRARY_PATH"] = f"{ld_path}:{_JAZZY_LIB}" if ld_path else _JAZZY_LIB
    # Remove system Jazzy Python 3.12 packages from PYTHONPATH and sys.path.
    # They cause ABI crashes when mixed with the bundled Python 3.11 rclpy
    # (C assertion failure in rcl_interfaces message conversion).
    _sys_jazzy = "/opt/ros/jazzy/lib/python3.12/site-packages"
    if _sys_jazzy in os.environ.get("PYTHONPATH", ""):
        parts = os.environ["PYTHONPATH"].split(os.pathsep)
        os.environ["PYTHONPATH"] = os.pathsep.join(p for p in parts if p != _sys_jazzy)
    sys.path[:] = [p for p in sys.path if p != _sys_jazzy]
    # Prepend bundled rclpy (Python 3.11) so it takes priority.
    if os.path.isdir(_JAZZY_RCLPY) and _JAZZY_RCLPY not in sys.path:
        sys.path.insert(0, _JAZZY_RCLPY)
    os.environ.setdefault("ROS_DISTRO", "jazzy")
    os.environ.setdefault("RMW_IMPLEMENTATION", "rmw_fastrtps_cpp")

# ==============================================================================
# CRITICAL: SimulationApp MUST be created before ANY other Omniverse imports.
# This is the #1 footgun in Isaac Sim standalone scripts.
# ==============================================================================
from isaacsim import SimulationApp

CONFIG = {
    "headless": False,
    "width": 1920,
    "height": 1080,
    "renderer": "RayTracedLighting",
    "anti_aliasing": "FXAA",
}


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Project Starlink — Isaac Sim Launcher"
    )
    parser.add_argument("--headless", action="store_true", help="Run without GUI")
    parser.add_argument(
        "--scene",
        type=str,
        default="",
        help="Path to USD scene file (empty = create new scene)",
    )
    parser.add_argument(
        "--num-steps",
        type=int,
        default=0,
        help="Number of physics steps to run (0 = run forever)",
    )
    return parser.parse_args()


def main():
    """Launch Isaac Sim with Starlink scene and single drone (Phase 1)."""
    args = parse_args()

    if args.headless:
        CONFIG["headless"] = True

    # -------------------------------------------------------------------------
    # Step 1: Create SimulationApp (loads Omniverse Kit + extensions)
    # -------------------------------------------------------------------------
    simulation_app = SimulationApp(launch_config=CONFIG)
    print("[Starlink] SimulationApp initialized")

    # -------------------------------------------------------------------------
    # Step 2: NOW import everything else (extensions loaded by SimulationApp)
    # -------------------------------------------------------------------------
    import numpy as np
    import omni.usd
    from isaacsim.core.api import World
    from pxr import Gf, UsdGeom, UsdPhysics  # noqa: F401 — used in Day 4 scene construction

    # Pegasus path: extension source lives in deps/, not pip-installed
    _pegasus_ext = "/workspace/starlink/deps/pegasus/extensions/pegasus.simulator"
    if _pegasus_ext not in sys.path:
        sys.path.insert(0, _pegasus_ext)

    # Pegasus requires pymavlink (pulled in by PX4MavlinkBackend import chain).
    # Install at runtime if missing — lightweight dep, only needed inside Docker.
    try:
        import pymavlink  # noqa: F401
    except ImportError:
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pymavlink", "-q"])

    # Pegasus imports
    from pegasus.simulator.logic.interface.pegasus_interface import PegasusInterface
    from pegasus.simulator.logic.vehicles.multirotor import Multirotor, MultirotorConfig
    # NOTE: Pegasus ROS2Backend is disabled — it crashes due to ABI mismatch
    # between system Jazzy (Python 3.12) and Isaac Sim's bundled rclpy (Python 3.11).
    # ROS 2 publishing is handled by Isaac Sim's bridge extension + OmniGraph instead.
    from pegasus.simulator.logic.thrusters import QuadraticThrustCurve
    from pegasus.simulator.logic.dynamics import LinearDrag
    from pegasus.simulator.params import ROBOTS

    # Project imports
    sys.path.insert(0, "/workspace/starlink")
    from thermalsight_ooda.ooda_backend import OODABackend

    # Ensure logs directory exists for flight data
    os.makedirs("/workspace/starlink/logs", exist_ok=True)

    # -------------------------------------------------------------------------
    # Step 3: Create World with 50Hz physics (PID layer frequency)
    # -------------------------------------------------------------------------
    world = World(
        stage_units_in_meters=1.0,
        physics_dt=1.0 / 50.0,  # 50 Hz for PID controller (OODA Layer 1)
        rendering_dt=1.0 / 30.0,  # 30 Hz render
    )
    print("[Starlink] World created (50Hz physics, 30Hz render)")

    # -------------------------------------------------------------------------
    # Step 4: Load or create scene
    # -------------------------------------------------------------------------
    if args.scene and args.scene.strip():
        print(f"[Starlink] Loading scene: {args.scene}")
        omni.usd.get_context().open_stage(args.scene)
        simulation_app.update()
    else:
        print("[Starlink] Creating new empty scene")
        # The warehouse scene will be built in Day 4
        # For now, create a ground plane for gravity testing
        world.scene.add_default_ground_plane()

    # -------------------------------------------------------------------------
    # Step 5: Initialize Pegasus interface
    # -------------------------------------------------------------------------
    pegasus_interface = PegasusInterface()
    pegasus_interface._world = world  # Register our World so Vehicle.__init__ can find it
    print("[Starlink] Pegasus interface initialized")

    # -------------------------------------------------------------------------
    # Step 6: Configure the Iris quadcopter
    # -------------------------------------------------------------------------
    # Pegasus Iris model — provides the USD mesh + physical properties
    iris_config = MultirotorConfig()

    # Thrust model: F = k_f * omega^2 (Pegasus default QuadraticThrustCurve)
    iris_config.thrust_curve = QuadraticThrustCurve()

    # Aerodynamic drag model
    iris_config.drag = LinearDrag()

    # Backends: OODABackend handles flight control.
    # ROS 2 telemetry is published via OmniGraph (Day 2), not Pegasus ROS2Backend.
    ooda_backend = OODABackend(vehicle_id=0)
    iris_config.backends = [ooda_backend]

    # -------------------------------------------------------------------------
    # Step 7: Spawn drone at hover position above Aisle 1
    # -------------------------------------------------------------------------
    # Phase 1: single drone, Aisle 1, hover at 1.5m
    initial_position = np.array([0.0, 0.0, 1.5])  # Adjusted in Day 4 for actual scene
    initial_orientation = np.array(
        [0.0, 0.0, 0.0, 1.0]
    )  # Identity quaternion [qx,qy,qz,qw]

    iris = Multirotor(
        "/World/drone0",
        ROBOTS["Iris"],
        0,  # vehicle_id
        initial_position,
        initial_orientation,
        config=iris_config,
    )
    print(f"[Starlink] Iris drone spawned at position {initial_position}")

    # -------------------------------------------------------------------------
    # Step 8: Create OmniGraph ROS 2 publishers
    # -------------------------------------------------------------------------
    import omni.graph.core as og

    keys = og.Controller.Keys
    try:
        # Clock publisher: /clock
        og.Controller.edit(
            {"graph_path": "/ROS2Clock", "evaluator_name": "execution"},
            {
                keys.CREATE_NODES: [
                    ("OnTick", "omni.graph.action.OnTick"),
                    ("ReadSimTime", "isaacsim.core.nodes.IsaacReadSimulationTime"),
                    ("PublishClock", "isaacsim.ros2.bridge.ROS2PublishClock"),
                ],
                keys.CONNECT: [
                    ("OnTick.outputs:tick", "PublishClock.inputs:execIn"),
                    ("ReadSimTime.outputs:simulationTime", "PublishClock.inputs:timeStamp"),
                ],
            },
        )
        print("[Starlink] OmniGraph: /clock publisher created")

        # Odometry publisher: /drone0/odom
        og.Controller.edit(
            {"graph_path": "/ROS2Odom", "evaluator_name": "execution"},
            {
                keys.CREATE_NODES: [
                    ("OnTick", "omni.graph.action.OnTick"),
                    ("ReadSimTime", "isaacsim.core.nodes.IsaacReadSimulationTime"),
                    ("ComputeOdom", "isaacsim.core.nodes.IsaacComputeOdometry"),
                    ("PublishOdom", "isaacsim.ros2.bridge.ROS2PublishOdometry"),
                ],
                keys.SET_VALUES: [
                    ("ComputeOdom.inputs:chassisPrim", "/World/drone0"),
                    ("PublishOdom.inputs:topicName", "drone0/odom"),
                    ("PublishOdom.inputs:chassisFrameId", "drone0"),
                    ("PublishOdom.inputs:odomFrameId", "odom"),
                ],
                keys.CONNECT: [
                    ("OnTick.outputs:tick", "ComputeOdom.inputs:execIn"),
                    ("ReadSimTime.outputs:simulationTime", "PublishOdom.inputs:timeStamp"),
                    ("ComputeOdom.outputs:execOut", "PublishOdom.inputs:execIn"),
                    ("ComputeOdom.outputs:position", "PublishOdom.inputs:position"),
                    ("ComputeOdom.outputs:orientation", "PublishOdom.inputs:orientation"),
                    ("ComputeOdom.outputs:linearVelocity", "PublishOdom.inputs:linearVelocity"),
                    ("ComputeOdom.outputs:angularVelocity", "PublishOdom.inputs:angularVelocity"),
                ],
            },
        )
        print("[Starlink] OmniGraph: /drone0/odom publisher created")

        # TF publisher: /tf
        og.Controller.edit(
            {"graph_path": "/ROS2TF", "evaluator_name": "execution"},
            {
                keys.CREATE_NODES: [
                    ("OnTick", "omni.graph.action.OnTick"),
                    ("ReadSimTime", "isaacsim.core.nodes.IsaacReadSimulationTime"),
                    ("PublishTF", "isaacsim.ros2.bridge.ROS2PublishTransformTree"),
                ],
                keys.SET_VALUES: [
                    ("PublishTF.inputs:targetPrims", "/World/drone0"),
                ],
                keys.CONNECT: [
                    ("OnTick.outputs:tick", "PublishTF.inputs:execIn"),
                    ("ReadSimTime.outputs:simulationTime", "PublishTF.inputs:timeStamp"),
                ],
            },
        )
        print("[Starlink] OmniGraph: /tf publisher created")
    except Exception as e:
        print(f"[Starlink] OmniGraph setup failed: {e}")
        print("[Starlink] ROS 2 topics will not be published")

    # -------------------------------------------------------------------------
    # Step 9: Reset world and start simulation
    # -------------------------------------------------------------------------
    world.reset()
    print("[Starlink] World reset. Starting simulation...")
    print("[Starlink] Press Ctrl+C to stop (or close Isaac Sim window)")

    step_count = 0
    try:
        while simulation_app.is_running():
            # Step the world (physics + rendering)
            world.step(render=True)
            step_count += 1

            # Periodic status logging
            if step_count % 250 == 0:  # Every ~5 seconds at 50Hz
                state = iris.state
                pos = state.position if hasattr(state, "position") else "N/A"
                print(f"[Starlink] Step {step_count} | Drone position: {pos}")

            # Exit after N steps if specified
            if args.num_steps > 0 and step_count >= args.num_steps:
                print(f"[Starlink] Completed {args.num_steps} steps. Exiting.")
                break

    except KeyboardInterrupt:
        print("\n[Starlink] Simulation stopped by user")
    finally:
        print(f"[Starlink] Total steps: {step_count}")
        simulation_app.close()


if __name__ == "__main__":
    main()
