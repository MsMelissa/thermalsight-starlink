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
        os.environ["LD_LIBRARY_PATH"] = (
            f"{ld_path}:{_JAZZY_LIB}" if ld_path else _JAZZY_LIB
        )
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
        default="/workspace/starlink/scenes/datacenter_v1.usda",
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
    import yaml
    import omni.usd
    from isaacsim.core.api import World
    from pxr import Gf, PhysxSchema, UsdGeom, UsdPhysics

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

        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "pymavlink", "-q"]
        )
        import importlib

        importlib.invalidate_caches()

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
    from thermalsight_ooda.wind_disturbance import WindDisturbanceManager
    from thermalsight_ooda.datacenter_metrics import DataCenterMetrics
    from thermalsight_ooda.thermal_field_node import ThermalFieldNode
    from thermalsight_ooda.ambient_temp_node import AmbientTempNode
    from thermalsight_ooda.mpc_optimizer import ThermalMPCOptimizer

    # Ensure logs directory exists for flight data
    os.makedirs("/workspace/starlink/logs", exist_ok=True)

    # -------------------------------------------------------------------------
    # Step 2b: Initialize wind disturbance from rack layout config
    # -------------------------------------------------------------------------
    wind_manager = WindDisturbanceManager(
        config_path="/workspace/starlink/config/rack_layout.yaml"
    )
    print(f"[Starlink] Wind manager: {len(wind_manager.zones)} AC zones loaded")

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
    # Step 4: Initialize Pegasus + load Warehouse environment
    # -------------------------------------------------------------------------
    pegasus_interface = PegasusInterface()
    pegasus_interface._world = world
    print("[Starlink] Pegasus interface initialized")

    # Load Pegasus Warehouse environment (walls, ceiling, floor, lights, physics).
    # This goes to /World/layout. Our datacenter contents layer on top.
    try:
        import isaacsim.storage.native as nucleus

        nvidia_assets_path = nucleus.get_assets_root_path()
        warehouse_usd = (
            nvidia_assets_path + "/Isaac/Environments/Simple_Warehouse/warehouse.usd"
        )
        pegasus_interface.load_asset(warehouse_usd, "/World/layout")
        print("[Starlink] Pegasus Warehouse environment loaded at /World/layout")
    except Exception as e:
        print(f"[Starlink] Warehouse environment not available: {e}")
        print("[Starlink] Falling back to default ground plane")
        world.scene.add_default_ground_plane()

    simulation_app.update()

    # -------------------------------------------------------------------------
    # Step 5: Layer datacenter contents on top of environment
    # -------------------------------------------------------------------------
    # The datacenter scene contains ONLY racks, PDUs, cable trays, AC units,
    # and materials. No ground/lights/physics (provided by Warehouse above).
    _scene_loaded = False
    if args.scene and args.scene.strip() and os.path.isfile(args.scene):
        print(f"[Starlink] Layering datacenter contents: {args.scene}")
        stage = omni.usd.get_context().get_stage()
        scene_prim = stage.DefinePrim("/World/DataCenterScene", "Xform")
        scene_prim.GetReferences().AddReference(args.scene)
        simulation_app.update()
        _scene_loaded = True
        print("[Starlink] Datacenter contents loaded at /World/DataCenterScene")

    # -------------------------------------------------------------------------
    # Step 6: Configure the Iris quadcopter
    # -------------------------------------------------------------------------
    # Pegasus Iris model — provides the USD mesh + physical properties
    iris_config = MultirotorConfig()

    # Thrust model: F = k_f * omega^2 (Pegasus default QuadraticThrustCurve)
    iris_config.thrust_curve = QuadraticThrustCurve()

    # Aerodynamic drag model
    iris_config.drag = LinearDrag()

    # Backends: OODABackend handles flight control + wind disturbance rejection.
    # ROS 2 telemetry is published via OmniGraph (Day 2), not Pegasus ROS2Backend.
    ooda_backend = OODABackend(vehicle_id=0, wind_manager=wind_manager)
    iris_config.backends = [ooda_backend]

    # -------------------------------------------------------------------------
    # Step 7: Spawn drone at hover position above hot aisle 1
    # -------------------------------------------------------------------------
    # Phase 1: single drone, hot aisle 1 start, hover at 1.5m
    initial_position = np.array([1.2108, -1.8, 1.5])  # Aisle 1 start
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
    # Step 7b: Collision — rack boxes + drone sphere collider
    # -------------------------------------------------------------------------
    # Rack dimensions from bbox probe (meters)
    RACK_DEPTH = 1.4216
    RACK_WIDTH = 0.6035
    RACK_HEIGHT = 3.1663
    RACK_HALF_HEIGHT = RACK_HEIGHT / 2.0

    stage = omni.usd.get_context().get_stage()

    with open("/workspace/starlink/config/rack_layout.yaml") as f_col:
        col_cfg = yaml.safe_load(f_col)

    # 12 invisible collision boxes at rack visual centers
    UsdGeom.Xform.Define(stage, "/World/Colliders")
    for rack in col_cfg["racks"]:
        rid = rack["id"]
        vc = rack["position"]  # visual center from YAML
        box_path = f"/World/Colliders/{rid}_collider"
        box = UsdGeom.Cube.Define(stage, box_path)
        box.GetSizeAttr().Set(1.0)
        xf = UsdGeom.Xformable(box)
        xf.AddTranslateOp().Set(Gf.Vec3d(vc[0], vc[1], RACK_HALF_HEIGHT))
        xf.AddScaleOp().Set(Gf.Vec3f(RACK_DEPTH, RACK_WIDTH, RACK_HEIGHT))
        UsdPhysics.CollisionAPI.Apply(box.GetPrim())
        physx_col = PhysxSchema.PhysxCollisionAPI.Apply(box.GetPrim())
        physx_col.CreateContactOffsetAttr(0.02)
        physx_col.CreateRestOffsetAttr(0.01)
        UsdGeom.Imageable(box.GetPrim()).MakeInvisible()
        print(
            f"[Collision] {rid} box at "
            f"({vc[0]:.4f}, {vc[1]:.4f}, {RACK_HALF_HEIGHT:.4f})"
        )

    # Drone sphere collider — applied before world.reset() so PhysX picks it up
    drone_body_path = "/World/drone0/body"
    if not stage.GetPrimAtPath(drone_body_path).IsValid():
        drone_body_path = "/World/drone0"
    collider_path = f"{drone_body_path}/drone_collider"
    sphere = UsdGeom.Sphere.Define(stage, collider_path)
    sphere.GetRadiusAttr().Set(0.2)
    UsdPhysics.CollisionAPI.Apply(sphere.GetPrim())
    physx_col = PhysxSchema.PhysxCollisionAPI.Apply(sphere.GetPrim())
    physx_col.CreateContactOffsetAttr(0.02)
    physx_col.CreateRestOffsetAttr(0.01)
    UsdGeom.Imageable(sphere.GetPrim()).MakeInvisible()
    print(f"[Collision] drone0 sphere collider r=0.2m at {collider_path}")

    simulation_app.update()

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
                    (
                        "ReadSimTime.outputs:simulationTime",
                        "PublishClock.inputs:timeStamp",
                    ),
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
                    (
                        "ReadSimTime.outputs:simulationTime",
                        "PublishOdom.inputs:timeStamp",
                    ),
                    ("ComputeOdom.outputs:execOut", "PublishOdom.inputs:execIn"),
                    ("ComputeOdom.outputs:position", "PublishOdom.inputs:position"),
                    (
                        "ComputeOdom.outputs:orientation",
                        "PublishOdom.inputs:orientation",
                    ),
                    (
                        "ComputeOdom.outputs:linearVelocity",
                        "PublishOdom.inputs:linearVelocity",
                    ),
                    (
                        "ComputeOdom.outputs:angularVelocity",
                        "PublishOdom.inputs:angularVelocity",
                    ),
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
                    (
                        "ReadSimTime.outputs:simulationTime",
                        "PublishTF.inputs:timeStamp",
                    ),
                ],
            },
        )
        print("[Starlink] OmniGraph: /tf publisher created")
    except Exception as e:
        print(f"[Starlink] OmniGraph setup failed: {e}")
        print("[Starlink] ROS 2 topics will not be published")

    # -------------------------------------------------------------------------
    # Step 9: Initialize thermal visualization + metrics
    # -------------------------------------------------------------------------
    rack_visualizer = None
    thermal_field = None
    ambient_temp = None
    dc_metrics = None

    with open("/workspace/starlink/config/rack_layout.yaml") as f:
        layout_cfg = yaml.safe_load(f)

    # When scene is loaded via reference, the scene's default prim (World)
    # becomes the reference root, so children appear at:
    # /World/DataCenterScene/DataCenter/Row_A/rack_01  (not .../World/DataCenter/...)
    _scene_prefix = "/World/DataCenterScene" if _scene_loaded else "/World"
    rack_prim_paths = [
        f"{_scene_prefix}/DataCenter/Row_{r['row']}/{r['id']}"
        for r in layout_cfg["racks"]
    ]

    # Rack visualizer needs the stage after scene is loaded
    try:
        stage = omni.usd.get_context().get_stage()
        from thermalsight_ooda.rack_visualizer import RackVisualizer

        rack_visualizer = RackVisualizer(stage, rack_prim_paths)
        print("[Starlink] RackVisualizer initialized")
    except Exception as e:
        print(f"[Starlink] RackVisualizer init failed: {e}")

    _config_path = "/workspace/starlink/config/rack_layout.yaml"
    thermal_field = ThermalFieldNode(rack_config_path=_config_path, seed=42)
    ambient_temp = AmbientTempNode(base_temp_f=95.0)
    mpc_optimizer = ThermalMPCOptimizer(target_temp=75.0, max_cooling_boost=2.0)
    dc_metrics = DataCenterMetrics(num_racks=12)
    print(
        f"[Starlink] ThermalFieldNode ({len(thermal_field.rack_ids)} racks) "
        f"+ AmbientTempNode + MPC initialized"
    )

    # Update patrol waypoints from config
    patrol_wps = layout_cfg.get("patrol_waypoints", {}).get("drone0", [])
    if patrol_wps:
        ooda_backend._patrol_waypoints = [np.array(wp) for wp in patrol_wps]
        ooda_backend._target_position = ooda_backend._patrol_waypoints[0].copy()
        print(f"[Starlink] Patrol waypoints updated: {len(patrol_wps)} points")

    # Investigate positions — at nearest aisle center, rack's Y, patrol altitude
    # Row A/B → aisle 1 (between A and B fronts)
    # Row C   → aisle 2 (between B and C backs)
    aisle_1_x = layout_cfg["aisles"]["aisle_1_center_x"]
    aisle_2_x = layout_cfg["aisles"]["aisle_2_center_x"]
    investigate_positions = {}
    for rack in layout_cfg["racks"]:
        rid = rack["id"]
        pos = rack["position"]
        row = rack["row"]
        inv_x = aisle_1_x if row in ("A", "B") else aisle_2_x
        investigate_positions[rid] = [inv_x, pos[1], 1.5]
    ooda_backend.set_investigate_positions(investigate_positions)
    ooda_backend.set_mpc_optimizer(mpc_optimizer, thermal_field)
    print(
        f"[Starlink] Investigate positions computed for {len(investigate_positions)} racks"
    )

    # Aisle-aware waypoint router for safe cross-aisle paths
    from thermalsight_ooda.waypoint_router import WaypointRouter

    router = WaypointRouter(config_path=_config_path)
    ooda_backend.set_router(router)
    investigate_aisles = {r["id"]: r["investigate_aisle"] for r in layout_cfg["racks"]}
    ooda_backend.set_investigate_aisles(investigate_aisles)
    print("[Starlink] WaypointRouter + investigate aisles configured")

    # -------------------------------------------------------------------------
    # Step 10: Reset world and start simulation
    # -------------------------------------------------------------------------
    world.reset()
    print("[Starlink] World reset. Starting simulation...")
    print("[Starlink] Press Ctrl+C to stop (or close Isaac Sim window)")

    step_count = 0
    try:
        while simulation_app.is_running():
            # Step the world. render=True is required even in headless mode —
            # it ensures PhysX completes simulate→fetchResults synchronously
            # before Pegasus backend callbacks read state / apply forces.
            # Without it, backend reads overlap with physics worker threads.
            world.step(render=True)
            step_count += 1

            # --- Thermal update at ~1Hz (every 50 physics steps) ---
            if step_count % 50 == 0 and thermal_field is not None:
                sim_time = step_count / 50.0
                amb_f = ambient_temp.get_temperature_f(sim_time)
                extreme = ambient_temp.is_extreme_heat(sim_time)
                temps = thermal_field.step(
                    dt=1.0, sim_time=sim_time, ambient_extreme=extreme
                )

                # Push thermal + ambient data into OODA loop
                ooda_backend.set_thermal_data(temps)
                ooda_backend.set_ambient_temp_f(amb_f)

                if extreme and step_count % 250 == 0:
                    print(
                        f"[Ambient] Exterior temp {amb_f:.1f}°F — "
                        f"1.3x cooling boost active"
                    )

                utilization = dc_metrics.compute_utilization_ramp(sim_time)
                pue = dc_metrics.compute_pue(temps, utilization)

                # Update rack emissive colors
                if rack_visualizer is not None:
                    rack_visualizer.update_all(temps)

                # Log every 5 seconds
                if step_count % 250 == 0:
                    state = iris.state
                    pos = state.position if hasattr(state, "position") else "N/A"
                    hot_id = max(temps, key=temps.get)
                    hot_temp = temps[hot_id]
                    status = thermal_field.get_status(hot_id)
                    anomalies = thermal_field.get_anomalies()
                    anom_str = (
                        f" | ANOMALIES: {[a['rack_id'] for a in anomalies]}"
                        if anomalies
                        else ""
                    )
                    print(
                        f"[t={sim_time:.1f}s] PUE={pue:.2f} | "
                        f"Util={utilization:.2f} | "
                        f"{hot_id}={hot_temp:.1f}C ({status}) | "
                        f"Amb={amb_f:.0f}F | "
                        f"Phase={ooda_backend.phase.value} | "
                        f"Drone pos={pos}{anom_str}"
                    )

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
