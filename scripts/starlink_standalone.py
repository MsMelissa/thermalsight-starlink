"""starlink_standalone.py — Main Isaac Sim standalone launcher for Project Starlink.

Loads the warehouse scene, spawns a single Iris drone with OODABackend + ROS2Backend,
and starts the simulation loop. This is the primary entry point.

Usage (inside Docker container or Isaac Sim Python env):
    python scripts/starlink_standalone.py
    # or with isaac_run wrapper:
    isaac_run scripts/starlink_standalone.py

Environment:
    Isaac Sim 5.1.0 | Pegasus v5.1.0 | ROS 2 Humble | Python 3.11
"""

import argparse
import sys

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

    # Pegasus imports
    from pegasus.simulator.logic.interface.pegasus_interface import PegasusInterface
    from pegasus.simulator.logic.vehicles.multirotor import Multirotor, MultirotorConfig
    try:
        from pegasus.simulator.logic.backends.ros2_backend import ROS2Backend
    except ImportError:
        ROS2Backend = None
        print("[Starlink] ROS2Backend not available — skipping")
    from pegasus.simulator.logic.thrusters import QuadraticThrustCurve
    from pegasus.simulator.logic.dynamics import LinearDrag
    from pegasus.simulator.params import ROBOTS

    # Project imports
    sys.path.insert(0, "/workspace/starlink")
    from thermalsight_ooda.ooda_backend import OODABackend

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
    pegasus_interface = PegasusInterface()  # noqa: F841 — manages scene lifecycle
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

    # Backends: OODABackend (our control) + ROS2Backend (telemetry publishing)
    ooda_backend = OODABackend()
    backends = [ooda_backend]
    if ROS2Backend is not None:
        ros2_backend = ROS2Backend(vehicle_id=0, namespace="drone0")
        backends.append(ros2_backend)
    else:
        print("[Starlink] Running without ROS2Backend")
    iris_config.backends = backends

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
    # Step 8: Reset world and start simulation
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
