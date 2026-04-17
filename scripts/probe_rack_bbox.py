"""probe_rack_bbox.py — Measure rack mesh bounding box and origin offset.

Day 6 Step A.1: The rack USD mesh origin is NOT at the center of the rack.
This script measures the actual bounding box to determine:
  1. Where the visual mesh extends relative to the prim origin
  2. The origin-to-center offset (critical for collision box placement)
  3. How rotation (0° vs 180°) affects the visual footprint

Usage (inside Docker):
    /isaac-sim/python.sh scripts/probe_rack_bbox.py
"""

from isaacsim import SimulationApp

CONFIG = {"headless": True, "width": 1280, "height": 720}
simulation_app = SimulationApp(launch_config=CONFIG)

import omni.usd
from pxr import Gf, Usd, UsdGeom

RACK_USD = (
    "/workspace/starlink/assets/datacenter/Assets/DigitalTwin"
    "/Assets/Datacenter/Racks/Rack_42U_A/Rack_42U_A_01.usd"
)

# ---- Check asset metersPerUnit ----
asset_stage = Usd.Stage.Open(RACK_USD)
asset_mpu = UsdGeom.GetStageMetersPerUnit(asset_stage)
print(f"\n{'=' * 70}")
print(f"Rack asset metersPerUnit: {asset_mpu}")
print(f"{'=' * 70}")
del asset_stage

# ---- Create a meters-scale stage ----
stage = omni.usd.get_context().get_stage()
UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(stage, 1.0)

root = UsdGeom.Xform.Define(stage, "/World")
stage.SetDefaultPrim(root.GetPrim())


def probe_rack(label, prim_path, translate, rotate_z, scale_val):
    """Place a rack reference with given transform and measure its world bbox."""
    prim = stage.DefinePrim(prim_path, "Xform")
    prim.GetReferences().AddReference(RACK_USD)

    xf = UsdGeom.Xformable(prim)
    xf.AddTranslateOp().Set(Gf.Vec3d(*translate))
    if rotate_z != 0:
        xf.AddRotateZOp().Set(float(rotate_z))
    xf.AddScaleOp().Set(Gf.Vec3f(scale_val, scale_val, scale_val))

    # Flush the stage so bbox is computed correctly
    simulation_app.update()
    simulation_app.update()

    bbox_cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default"])
    bbox = bbox_cache.ComputeWorldBound(prim)

    # GetRange() returns the range in the bbox's LOCAL frame (ignores transform).
    # ComputeAlignedRange() applies the transform matrix to get world-space AABB.
    rng_local = bbox.GetRange()
    rng = bbox.ComputeAlignedRange()
    bmin = rng.GetMin()
    bmax = rng.GetMax()
    size = rng.GetSize()
    center = (bmin + bmax) / 2.0

    # Also print the bbox transform matrix for debugging
    mtx = bbox.GetMatrix()

    # Offset = bbox center - prim translate (world-space)
    offset = Gf.Vec3d(
        center[0] - translate[0], center[1] - translate[1], center[2] - translate[2]
    )

    print(f"\n--- {label} ---")
    print(
        f"  Prim translate: ({translate[0]:.4f}, {translate[1]:.4f}, {translate[2]:.4f})"
    )
    print(f"  Rotation Z: {rotate_z}°")
    print(f"  Scale: {scale_val}")
    print(
        f"  BBox local range: min=({rng_local.GetMin()[0]:.4f}, {rng_local.GetMin()[1]:.4f}, {rng_local.GetMin()[2]:.4f}) "
        f"max=({rng_local.GetMax()[0]:.4f}, {rng_local.GetMax()[1]:.4f}, {rng_local.GetMax()[2]:.4f})"
    )
    print(
        f"  BBox matrix scale row: ({mtx[0][0]:.6f}, {mtx[1][1]:.6f}, {mtx[2][2]:.6f})"
    )
    print(f"  WORLD BBox min:    ({bmin[0]:.4f}, {bmin[1]:.4f}, {bmin[2]:.4f})")
    print(f"  WORLD BBox max:    ({bmax[0]:.4f}, {bmax[1]:.4f}, {bmax[2]:.4f})")
    print(f"  WORLD BBox size:   ({size[0]:.4f}, {size[1]:.4f}, {size[2]:.4f})")
    print(f"  WORLD BBox center: ({center[0]:.4f}, {center[1]:.4f}, {center[2]:.4f})")
    print(
        f"  Origin→center offset: ({offset[0]:.4f}, {offset[1]:.4f}, {offset[2]:.4f})"
    )

    return {
        "min": (bmin[0], bmin[1], bmin[2]),
        "max": (bmax[0], bmax[1], bmax[2]),
        "size": (size[0], size[1], size[2]),
        "center": (center[0], center[1], center[2]),
        "offset": (offset[0], offset[1], offset[2]),
    }


scale = asset_mpu  # 0.01 for cm-authored assets

# Case 1: Rack at origin, NO rotation (Row B config: rot=0°)
r0 = probe_rack(
    "Rack at origin, rotation=0° (Row B)",
    "/World/Rack_rot0",
    translate=(0.0, 0.0, 0.0),
    rotate_z=0,
    scale_val=scale,
)

# Case 2: Rack at origin, rotation=180° (Row A / Row C config)
r180 = probe_rack(
    "Rack at origin, rotation=180° (Row A / Row C)",
    "/World/Rack_rot180",
    translate=(0.0, 0.0, 0.0),
    rotate_z=180,
    scale_val=scale,
)

# Case 3: Rack at current Row A position (X=0, Y=-0.9, rot=180°)
rA = probe_rack(
    "Row A rack_01 (current YAML: X=0, Y=-0.9, rot=180°)",
    "/World/Rack_rowA",
    translate=(0.0, -0.9, 0.0),
    rotate_z=180,
    scale_val=scale,
)

# Case 4: Rack at current Row B position (X=2.07, Y=-0.9, rot=0°)
rB = probe_rack(
    "Row B rack_05 (current YAML: X=2.07, Y=-0.9, rot=0°)",
    "/World/Rack_rowB",
    translate=(2.07, -0.9, 0.0),
    rotate_z=0,
    scale_val=scale,
)

# Case 5: Rack at current Row C position (X=4.14, Y=-0.9, rot=180°)
rC = probe_rack(
    "Row C rack_09 (current YAML: X=4.14, Y=-0.9, rot=180°)",
    "/World/Rack_rowC",
    translate=(4.14, -0.9, 0.0),
    rotate_z=180,
    scale_val=scale,
)

# ---- Derived analysis ----
print(f"\n{'=' * 70}")
print("ANALYSIS: Visual extent of current layout")
print(f"{'=' * 70}")

# Row A rightmost edge (visual max X)
print(f"\nRow A rack_01 (rot=180°):")
print(f"  Visual X range: {rA['min'][0]:.4f} to {rA['max'][0]:.4f}")

print(f"\nRow B rack_05 (rot=0°):")
print(f"  Visual X range: {rB['min'][0]:.4f} to {rB['max'][0]:.4f}")

print(f"\nRow C rack_09 (rot=180°):")
print(f"  Visual X range: {rC['min'][0]:.4f} to {rC['max'][0]:.4f}")

# Gap between Row A and Row B
gap_AB = rB["min"][0] - rA["max"][0]
gap_BC = rC["min"][0] - rB["max"][0]
print(f"\nVisual gap Row A→B: {gap_AB:.4f}m (should be ~1.0m hot aisle)")
print(f"Visual gap Row B→C: {gap_BC:.4f}m (should be ~1.5m cold aisle)")
print(
    f"Gap ratio B-C / A-B: {gap_BC / gap_AB:.2f}x"
    if gap_AB != 0
    else "Gap A-B is zero!"
)

# Size in meters (from rot=0 probe at origin)
print(f"\n{'=' * 70}")
print("RACK DIMENSIONS (meters, from rot=0 probe)")
print(f"{'=' * 70}")
print(f"  X extent (depth): {r0['size'][0]:.4f}m")
print(f"  Y extent (width): {r0['size'][1]:.4f}m")
print(f"  Z extent (height): {r0['size'][2]:.4f}m")
print(f"  Origin→center X offset (rot=0): {r0['offset'][0]:.4f}m")
print(f"  Origin→center X offset (rot=180): {r180['offset'][0]:.4f}m")

simulation_app.close()
print("\n[probe_rack_bbox] Done.")
