"""preview_datacenter.py — Compose full visual scene for GUI validation + screenshots.

Runs in Isaac Sim GUI (Windows native, NOT Docker). Loads Pegasus Warehouse
environment + datacenter contents + Iris drone mesh. Does NOT start simulation —
just leaves the scene open for camera navigation and screenshot capture.

Usage from Windows PowerShell:
    cd C:\\isaacsim
    .\\isaac-sim.bat --exec "C:\\Users\\mel-x\\project\\starlink\\scripts\\preview_datacenter.py"

OR paste into Isaac Sim Script Editor (Window → Script Editor) and run.

This script is for visual validation and portfolio screenshots ONLY.
It is NOT the simulation runtime — that remains starlink_standalone.py in Docker.
"""

import os
import sys

# ===========================================================================
# Configuration — edit these paths for your Windows environment
# ===========================================================================

# Path to the datacenter scene (portable version with relative paths)
SCENE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "scenes",
    "datacenter_v1_portable.usda",
)

# Drone spawn position (hot aisle 1 start, 1.5m altitude)
# These will be overwritten from rack_layout.yaml if available
DRONE_POSITION = [0.7, -1.0, 1.5]

# ===========================================================================
# If running as standalone script (not from Script Editor), create SimApp
# ===========================================================================
_standalone = False
try:
    import omni.usd
except ImportError:
    _standalone = True
    from isaacsim import SimulationApp

    app = SimulationApp({"headless": False, "width": 1920, "height": 1080})
    import omni.usd

import numpy as np
import omni.kit.app
from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade

# ===========================================================================
# Step 1: Load Pegasus Warehouse environment
# ===========================================================================
print("[Preview] Loading Pegasus Warehouse environment...")

stage = omni.usd.get_context().get_stage()

try:
    import isaacsim.storage.native as nucleus

    nvidia_assets_path = nucleus.get_assets_root_path()
    if nvidia_assets_path:
        warehouse_usd = (
            nvidia_assets_path + "/Isaac/Environments/Simple_Warehouse/warehouse.usd"
        )
        layout_prim = stage.DefinePrim("/World/layout")
        layout_prim.GetReferences().AddReference(warehouse_usd)
        print(f"[Preview] Warehouse loaded from: {warehouse_usd}")
    else:
        print(
            "[Preview] WARNING: Nucleus assets not available — no warehouse environment"
        )
except Exception as e:
    print(f"[Preview] WARNING: Could not load warehouse: {e}")
    print("[Preview] Scene will render without environment shell")

# ===========================================================================
# Step 2: Layer datacenter contents on top
# ===========================================================================
print(f"[Preview] Loading datacenter scene: {SCENE_PATH}")

if os.path.isfile(SCENE_PATH):
    dc_prim = stage.DefinePrim("/World/DataCenterScene", "Xform")
    dc_prim.GetReferences().AddReference(SCENE_PATH)
    print("[Preview] Datacenter contents loaded at /World/DataCenterScene")
else:
    print(f"[Preview] ERROR: Scene file not found: {SCENE_PATH}")
    print("[Preview] Make sure you've run build_datacenter_scene.py first")

# ===========================================================================
# Step 3: Try to load patrol waypoints from config
# ===========================================================================
config_path = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "config",
    "rack_layout.yaml",
)
try:
    import yaml

    with open(config_path, encoding="utf-8") as f:
        layout = yaml.safe_load(f)
    wp = layout.get("patrol_waypoints", {}).get("drone0", [])
    if wp:
        DRONE_POSITION = wp[0]  # first waypoint
        print(f"[Preview] Drone position from config: {DRONE_POSITION}")
except Exception:
    print(f"[Preview] Using default drone position: {DRONE_POSITION}")

# ===========================================================================
# Step 4: Add a simple drone stand-in (sphere marker, no Pegasus needed)
# ===========================================================================
# We add a small visual marker at the drone position so you can see where
# the drone would be. No motors, PID, or backends — just a visual.
print(f"[Preview] Placing drone marker at {DRONE_POSITION}")

drone_path = "/World/DroneMarker"
drone_sphere = UsdGeom.Sphere.Define(stage, drone_path)
drone_sphere.GetRadiusAttr().Set(0.15)  # 15cm radius sphere
xf = UsdGeom.Xformable(drone_sphere)
xf.AddTranslateOp().Set(Gf.Vec3d(*DRONE_POSITION))

# Bright green material so it's visible
drone_mat = UsdShade.Material.Define(stage, "/World/Looks/DroneMarker")
drone_shader = UsdShade.Shader.Define(stage, "/World/Looks/DroneMarker/Shader")
drone_shader.CreateIdAttr("UsdPreviewSurface")
drone_shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(
    Gf.Vec3f(0.0, 1.0, 0.2)
)
drone_shader.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(
    Gf.Vec3f(0.0, 0.8, 0.1)
)
drone_mat.CreateSurfaceOutput().ConnectToSource(
    drone_shader.ConnectableAPI(), "surface"
)
UsdShade.MaterialBindingAPI.Apply(drone_sphere.GetPrim()).Bind(drone_mat)

# ===========================================================================
# Step 5: Set camera to a good overview position
# ===========================================================================
try:
    from omni.kit.viewport.utility import get_active_viewport
    from isaacsim.core.utils.viewports import set_camera_view

    # Overview position: above and behind, looking at scene center
    hot_1_x = layout.get("aisles", {}).get("hot_aisle_1_center_x", 0.7)
    set_camera_view(
        eye=[hot_1_x, -5.0, 5.0],
        target=[hot_1_x + 1.0, 0.0, 1.0],
    )
    print("[Preview] Camera set to overview position")
except Exception as e:
    print(f"[Preview] Could not set camera: {e}")

# ===========================================================================
# Done — scene is ready for navigation
# ===========================================================================
print("\n[Preview] Scene composed. Navigate the viewport to validate layout.")
print("[Preview] Take screenshots via: Viewport → Capture Screenshot")
print("[Preview] Save portfolio shots to: docs/screenshots/day4_*.png")

if _standalone:
    print("\n[Preview] Press Ctrl+C to exit, or close the Isaac Sim window.")
    while app.is_running():
        app.update()
    app.close()
