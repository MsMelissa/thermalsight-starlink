"""starlink_windows.py — Windows Isaac Sim launcher for visual validation.

This is the VISUAL VALIDATION counterpart to starlink_standalone.py (Docker
headless production runtime). Same OODA logic, thermal model, MPC, and wind
disturbance — but runs on Windows with GUI for viewport inspection.

Why two launchers:
    Docker (starlink_standalone.py):
        - Production runtime. Headless. ROS 2 Jazzy bridge for telemetry.
        - Cannot render GUI (Vulkan limitation in WSL2 Docker containers).
        - Used for: development, unit tests, CI, headless validation.
    Windows (this file):
        - Visual validation only. GUI mode. No ROS 2 (Windows bundles Humble,
          not Jazzy; bridge fails but OODA loop doesn't need it).
        - Assets synced from WSL2 via robocopy (scripts/sync_to_windows.bat).
        - Used for: viewport inspection, screenshot/video capture, demos.

Differences from starlink_standalone.py:
    - Paths: C:\\starlink_win\\ instead of /workspace/starlink/
    - Scene: datacenter_v1_win.usda (Windows asset paths) instead of
      datacenter_v1.usda (Docker paths)
    - ROS 2: skipped entirely (Step 7 prints skip message)
    - YAML files opened with encoding="utf-8" (Windows defaults to cp1252)
    - Log directory: C:\\starlink_win\\logs\\
    - No sys.path stripping (no system Jazzy to conflict)

Usage (from PowerShell, with Windows Isaac Sim):
    cd C:\\isaacsim
    .\\python.bat C:\\starlink_win\\scripts\\starlink_windows.py
    .\\python.bat C:\\starlink_win\\scripts\\starlink_windows.py --num-steps 5000
    .\\python.bat C:\\starlink_win\\scripts\\starlink_windows.py --project-root D:\\starlink

Sync workflow:
    cd C:\\starlink_win
    .\\scripts\\sync_to_windows.bat
    cd C:\\isaacsim
    .\\python.bat C:\\starlink_win\\scripts\\starlink_windows.py

Environment:
    Windows Isaac Sim 5.1.0 | Pegasus v5.1.0 | Python 3.11 | RTX 4090
"""

import argparse
import os
import sys

# ==============================================================================
# CRITICAL: SimulationApp MUST be created before ANY other Omniverse imports.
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
        description="Project Starlink — Windows Visual Validation"
    )
    parser.add_argument("--headless", action="store_true", help="Run without GUI")
    parser.add_argument(
        "--project-root",
        type=str,
        default=r"C:\starlink_win",
        help="Path to project root on Windows filesystem",
    )
    parser.add_argument(
        "--num-steps",
        type=int,
        default=5000,
        help="Number of physics steps to run (0 = run forever)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Seed for global numpy RNG (wind turbulence). Deterministic replay.",
    )
    return parser.parse_args()


def main():
    """Launch Isaac Sim with full Day 5 OODA loop for visual validation."""
    args = parse_args()
    PROJECT_ROOT = args.project_root

    if args.headless:
        CONFIG["headless"] = True

    # Resolve all project paths
    config_path = os.path.join(PROJECT_ROOT, "config", "rack_layout.yaml")
    scene_path = os.path.join(PROJECT_ROOT, "scenes", "datacenter_v1_win.usda")
    logs_dir = os.path.join(PROJECT_ROOT, "logs")
    pegasus_ext = os.path.join(
        PROJECT_ROOT, "deps", "pegasus", "extensions", "pegasus.simulator"
    )

    # -------------------------------------------------------------------------
    # Step 1: Create SimulationApp
    # -------------------------------------------------------------------------
    simulation_app = SimulationApp(launch_config=CONFIG)
    print("[Starlink-Win] SimulationApp initialized")

    # -------------------------------------------------------------------------
    # Step 2: Import everything (after SimulationApp)
    # -------------------------------------------------------------------------
    import numpy as np
    import yaml
    import omni.usd
    from isaacsim.core.api import World
    from pxr import Gf, PhysxSchema, UsdGeom, UsdPhysics

    # Deterministic replay — seed the global numpy RNG used by
    # thermalsight_ooda/wind_disturbance.py:53 (the only unseeded
    # stochastic source; thermal_field_node + datacenter_metrics own
    # their own RandomState(seed=42)). All wind-turbulence draws downstream
    # of this call reproduce across runs with the same --seed.
    np.random.seed(args.seed)
    print(
        f"[Starlink-Win] Global numpy RNG seeded with {args.seed} "
        f"(deterministic replay)"
    )

    # Pegasus path
    if pegasus_ext not in sys.path:
        sys.path.insert(0, pegasus_ext)

    # pymavlink (Pegasus dependency)
    try:
        import pymavlink  # noqa: F401
    except ImportError:
        import subprocess

        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "pymavlink", "-q"]
        )
        import importlib

        importlib.invalidate_caches()

    from pegasus.simulator.logic.interface.pegasus_interface import PegasusInterface
    from pegasus.simulator.logic.vehicles.multirotor import Multirotor, MultirotorConfig
    from pegasus.simulator.logic.thrusters import QuadraticThrustCurve
    from pegasus.simulator.logic.dynamics import LinearDrag
    from pegasus.simulator.params import ROBOTS

    # Project imports
    if PROJECT_ROOT not in sys.path:
        sys.path.insert(0, PROJECT_ROOT)
    from thermalsight_ooda.ooda_backend import OODABackend
    from thermalsight_ooda.wind_disturbance import WindDisturbanceManager
    from thermalsight_ooda.datacenter_metrics import DataCenterMetrics
    from thermalsight_ooda.thermal_field_node import ThermalFieldNode
    from thermalsight_ooda.ambient_temp_node import AmbientTempNode
    from thermalsight_ooda.mpc_optimizer import ThermalMPCOptimizer
    from thermalsight_ooda.event_emitter import EventEmitter

    os.makedirs(logs_dir, exist_ok=True)

    # -------------------------------------------------------------------------
    # Step 2b: Wind disturbance
    # -------------------------------------------------------------------------
    wind_manager = WindDisturbanceManager(config_path=config_path)
    print(f"[Starlink-Win] Wind manager: {len(wind_manager.zones)} AC zones loaded")

    # -------------------------------------------------------------------------
    # Step 3: Create World
    # -------------------------------------------------------------------------
    world = World(
        stage_units_in_meters=1.0,
        physics_dt=1.0 / 50.0,
        rendering_dt=1.0 / 30.0,
    )
    print("[Starlink-Win] World created (50Hz physics, 30Hz render)")

    # -------------------------------------------------------------------------
    # Step 4: Pegasus + environment
    # -------------------------------------------------------------------------
    pegasus_interface = PegasusInterface()
    pegasus_interface._world = world
    print("[Starlink-Win] Pegasus interface initialized")

    try:
        import isaacsim.storage.native as nucleus

        nvidia_assets_path = nucleus.get_assets_root_path()
        warehouse_usd = (
            nvidia_assets_path + "/Isaac/Environments/Simple_Warehouse/warehouse.usd"
        )
        pegasus_interface.load_asset(warehouse_usd, "/World/layout")
        print("[Starlink-Win] Warehouse environment loaded at /World/layout")
    except Exception as e:
        print(f"[Starlink-Win] Warehouse not available: {e}")
        world.scene.add_default_ground_plane()

    simulation_app.update()

    # -------------------------------------------------------------------------
    # Step 5: Layer datacenter scene
    # -------------------------------------------------------------------------
    _scene_loaded = False
    if os.path.isfile(scene_path):
        print(f"[Starlink-Win] Layering datacenter contents: {scene_path}")
        stage = omni.usd.get_context().get_stage()
        scene_prim = stage.DefinePrim("/World/DataCenterScene", "Xform")
        scene_prim.GetReferences().AddReference(scene_path)
        simulation_app.update()
        _scene_loaded = True
        print("[Starlink-Win] Datacenter contents loaded at /World/DataCenterScene")
    else:
        print(f"[Starlink-Win] Scene file not found: {scene_path}")

    # -------------------------------------------------------------------------
    # Step 6: Configure Iris quadcopter
    # -------------------------------------------------------------------------
    iris_config = MultirotorConfig()
    iris_config.thrust_curve = QuadraticThrustCurve()
    iris_config.drag = LinearDrag()

    # Day 7 Pandora-hybrid dashboard: structured events to results/events.jsonl.
    # FastAPI service at palantir_integration/event_service.py tails this file.
    import atexit
    from pathlib import Path

    events_path = Path(PROJECT_ROOT) / "results" / "events.jsonl"
    event_emitter = EventEmitter(events_path)
    atexit.register(event_emitter.close)
    print(f"[Starlink-Win] Event emitter writing to {events_path}")

    ooda_backend = OODABackend(
        vehicle_id=0,
        wind_manager=wind_manager,
        log_dir=logs_dir,
        event_emitter=event_emitter,
    )
    iris_config.backends = [ooda_backend]

    initial_position = np.array([1.2108, -1.8, 1.5])  # Aisle 1 start
    initial_orientation = np.array([0.0, 0.0, 0.0, 1.0])

    iris = Multirotor(
        "/World/drone0",
        ROBOTS["Iris"],
        0,
        initial_position,
        initial_orientation,
        config=iris_config,
    )
    print(f"[Starlink-Win] Iris drone spawned at position {initial_position}")

    # -------------------------------------------------------------------------
    # Step 6b: Collision — rack boxes + drone sphere collider
    # -------------------------------------------------------------------------
    RACK_DEPTH = 1.4216
    RACK_WIDTH = 0.6035
    RACK_HEIGHT = 3.1663
    RACK_HALF_HEIGHT = RACK_HEIGHT / 2.0

    stage = omni.usd.get_context().get_stage()

    with open(config_path, encoding="utf-8") as f_col:
        col_cfg = yaml.safe_load(f_col)

    UsdGeom.Xform.Define(stage, "/World/Colliders")
    for rack in col_cfg["racks"]:
        rid = rack["id"]
        vc = rack["position"]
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
    # Step 7: OmniGraph ROS 2 publishers — SKIP on Windows
    # -------------------------------------------------------------------------
    # Windows Isaac Sim doesn't bundle ROS 2. OmniGraph publishers are skipped.
    # The OODA loop, thermal model, and MPC work without ROS 2.
    print("[Starlink-Win] ROS 2 OmniGraph skipped (Windows — no ROS 2 bridge)")

    # -------------------------------------------------------------------------
    # Step 8: Thermal visualization + metrics
    # -------------------------------------------------------------------------
    rack_visualizer = None
    thermal_field = None
    ambient_temp = None
    dc_metrics = None

    with open(config_path, encoding="utf-8") as f:
        layout_cfg = yaml.safe_load(f)

    _scene_prefix = "/World/DataCenterScene" if _scene_loaded else "/World"
    rack_prim_paths = [
        f"{_scene_prefix}/DataCenter/Row_{r['row']}/{r['id']}"
        for r in layout_cfg["racks"]
    ]

    try:
        stage = omni.usd.get_context().get_stage()
        from thermalsight_ooda.rack_visualizer import RackVisualizer

        rack_visualizer = RackVisualizer(stage, rack_prim_paths)
        print("[Starlink-Win] RackVisualizer initialized")
    except Exception as e:
        print(f"[Starlink-Win] RackVisualizer init failed: {e}")

    thermal_field = ThermalFieldNode(rack_config_path=config_path, seed=42)
    ambient_temp = AmbientTempNode(base_temp_f=95.0)
    mpc_optimizer = ThermalMPCOptimizer(target_temp=75.0, max_cooling_boost=2.0)
    dc_metrics = DataCenterMetrics(num_racks=12)
    print(
        f"[Starlink-Win] ThermalFieldNode ({len(thermal_field.rack_ids)} racks) "
        f"+ AmbientTempNode + MPC initialized"
    )

    # Patrol waypoints
    patrol_wps = layout_cfg.get("patrol_waypoints", {}).get("drone0", [])
    if patrol_wps:
        ooda_backend._patrol_waypoints = [np.array(wp) for wp in patrol_wps]
        ooda_backend._target_position = ooda_backend._patrol_waypoints[0].copy()
        print(f"[Starlink-Win] Patrol waypoints updated: {len(patrol_wps)} points")

    # Investigate positions — at nearest aisle center, rack's Y, patrol altitude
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
        f"[Starlink-Win] Investigate positions computed for "
        f"{len(investigate_positions)} racks"
    )

    # Aisle-aware waypoint router for safe cross-aisle paths
    from thermalsight_ooda.waypoint_router import WaypointRouter

    router = WaypointRouter(config_path=config_path)
    ooda_backend.set_router(router)
    investigate_aisles = {r["id"]: r["investigate_aisle"] for r in layout_cfg["racks"]}
    ooda_backend.set_investigate_aisles(investigate_aisles)
    print("[Starlink-Win] WaypointRouter + investigate aisles configured")

    # -------------------------------------------------------------------------
    # Step 9: Reset and run simulation
    # -------------------------------------------------------------------------
    # Tear down any pending physics-step subscriptions before the main loop.
    # Without this, the referenced datacenter USD's PhysicsScene prim and the
    # PhysicsScene created by World() desync, triggering the PhysX warning
    # "Physics scenes stepping is not the same, step subscription will be send
    # with later step" at startup — which was observed to intermittently leave
    # the drone with stale thrust inputs during early waypoint transit.
    # Evidence: isaacsim/core/api/simulation_context/simulation_context.py:977
    world.stop()
    world.reset()
    print("[Starlink-Win] World reset. Starting simulation...")
    print("[Starlink-Win] Press Ctrl+C or close window to stop")

    step_count = 0
    try:
        while simulation_app.is_running():
            world.step(render=True)
            step_count += 1

            # --- Thermal update at ~1Hz ---
            if step_count % 50 == 0 and thermal_field is not None:
                sim_time = step_count / 50.0
                amb_f = ambient_temp.get_temperature_f(sim_time)
                extreme = ambient_temp.is_extreme_heat(sim_time)
                temps = thermal_field.step(
                    dt=1.0, sim_time=sim_time, ambient_extreme=extreme
                )

                ooda_backend.set_thermal_data(temps)
                ooda_backend.set_ambient_temp_f(amb_f)

                if extreme and step_count % 250 == 0:
                    print(
                        f"[Ambient] Exterior temp {amb_f:.1f}°F — "
                        f"1.3x cooling boost active"
                    )

                utilization = dc_metrics.compute_utilization_ramp(sim_time)
                pue = dc_metrics.compute_pue(temps, utilization)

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

            if args.num_steps > 0 and step_count >= args.num_steps:
                print(f"[Starlink-Win] Completed {args.num_steps} steps. Exiting.")
                break

    except KeyboardInterrupt:
        print("\n[Starlink-Win] Simulation stopped by user")
    finally:
        print(f"[Starlink-Win] Total steps: {step_count}")
        simulation_app.close()


if __name__ == "__main__":
    main()
