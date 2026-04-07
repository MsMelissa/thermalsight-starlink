"""build_datacenter_scene.py — Assemble data center CONTENTS as a USD layer.

Creates ONLY the data center contents (racks, PDUs, cable trays, AC stand-ins,
materials). Does NOT create ground plane, lighting, physics scene, or environment
shell — those are provided by the Pegasus Warehouse environment at runtime.

At runtime, Pegasus loads the Warehouse at /World/layout, and starlink_standalone.py
layers this scene on top at /World/DataCenterScene.

The script queries actual rack bounding box dimensions before computing any
spacing, so layout adapts to the real USD asset geometry.

Usage (inside Docker):
    /isaac-sim/python.sh scripts/build_datacenter_scene.py

Output:
    scenes/datacenter_v1.usda          (absolute Docker paths)
    scenes/datacenter_v1_portable.usda (relative paths for native viewing)
    config/rack_layout.yaml            (updated with computed positions)
"""

import argparse
import os
import sys

import yaml

from isaacsim import SimulationApp

CONFIG = {"headless": True, "width": 1920, "height": 1080}


def parse_args():
    parser = argparse.ArgumentParser(description="Build datacenter scene")
    parser.add_argument("--headless", action="store_true", default=True)
    parser.add_argument(
        "--output",
        default="/workspace/starlink/scenes/datacenter_v1.usda",
        help="Output scene path (absolute Docker paths)",
    )
    parser.add_argument(
        "--output-portable",
        default="/workspace/starlink/scenes/datacenter_v1_portable.usda",
        help="Output scene path (relative paths for native viewing)",
    )
    parser.add_argument(
        "--config-output",
        default="/workspace/starlink/config/rack_layout.yaml",
        help="Output rack layout YAML",
    )
    return parser.parse_args()


# Aisle widths (meters)
HOT_AISLE_WIDTH = 1.0
COLD_AISLE_WIDTH = 1.2
RACK_GAP = 0.05  # gap between racks within a row
RACKS_PER_ROW = 4

# AC unit stand-in dimensions (meters)
AC_WIDTH = 1.0   # X
AC_DEPTH = 0.5   # Y
AC_HEIGHT = 1.5  # Z


def main():
    args = parse_args()
    CONFIG["headless"] = args.headless

    simulation_app = SimulationApp(launch_config=CONFIG)
    print("[BuildScene] SimulationApp initialized")

    import omni.usd
    from pxr import Gf, Kind, Sdf, Usd, UsdGeom, UsdShade

    # ---- Asset paths (container-relative) ----
    ASSET_ROOT = "/workspace/starlink/assets/datacenter/Assets/DigitalTwin"
    RACK_USD = f"{ASSET_ROOT}/Assets/Datacenter/Racks/Rack_42U_A/Rack_42U_A_01.usd"
    CABLE_TRAY_USD = (
        f"{ASSET_ROOT}/Assets/Datacenter/Facilities/Cable_Tray"
        "/Cable_Tray_61x299x5cm_A01_01.usd"
    )
    PDU_USD = (
        f"{ASSET_ROOT}/Assets/Datacenter/Power_Distribution"
        "/Controllers/PDU_A/rPDU_A_01.usd"
    )

    # ---- Create new stage ----
    stage = omni.usd.get_context().get_stage()
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)

    root = UsdGeom.Xform.Define(stage, "/World")
    Usd.ModelAPI(root.GetPrim()).SetKind(Kind.Tokens.assembly)
    stage.SetDefaultPrim(root.GetPrim())

    dc = UsdGeom.Xform.Define(stage, "/World/DataCenter")

    # ==================================================================
    # Step 1: Query actual rack dimensions from USD bounding box
    # ==================================================================
    print("[BuildScene] Querying rack bounding box...")
    probe_path = "/World/_RackProbe"
    probe_prim = stage.DefinePrim(probe_path, "Xform")
    probe_prim.GetReferences().AddReference(RACK_USD)

    # Must tick the app so the stage composes the reference
    simulation_app.update()
    simulation_app.update()

    bbox_cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default"])
    rack_bbox = bbox_cache.ComputeWorldBound(probe_prim)
    rack_range = rack_bbox.GetRange()
    rack_size = rack_range.GetSize()
    rack_min = rack_range.GetMin()

    print(f"  Rack bounding box min: ({rack_min[0]:.3f}, {rack_min[1]:.3f}, {rack_min[2]:.3f})")
    print(f"  Rack actual size: {rack_size[0]:.3f}m (X/depth) × {rack_size[1]:.3f}m (Y/width) × {rack_size[2]:.3f}m (Z/height)")

    rack_depth = rack_size[0]   # extent along X (depth into aisle)
    rack_width = rack_size[1]   # extent along Y (width along row)
    rack_height = rack_size[2]  # extent along Z (height)

    # Clean up probe
    stage.RemovePrim(probe_path)
    simulation_app.update()

    # ==================================================================
    # Step 2: Compute layout from actual dimensions
    # ==================================================================
    # Row positions along X:
    #   Row A center X = 0 (racks face +X into hot aisle 1)
    #   Hot aisle 1 center X = rack_depth/2 + HOT_AISLE_WIDTH/2
    #   Row B center X = rack_depth/2 + HOT_AISLE_WIDTH + rack_depth/2
    #   Cold aisle 2 between B and C
    #   Row C center X = Row B + rack_depth/2 + COLD_AISLE_WIDTH + rack_depth/2

    row_a_x = 0.0
    hot_aisle_1_x = rack_depth / 2 + HOT_AISLE_WIDTH / 2
    row_b_x = rack_depth + HOT_AISLE_WIDTH
    hot_aisle_2_x = row_b_x + rack_depth / 2 + HOT_AISLE_WIDTH / 2
    row_c_x = row_b_x + rack_depth + HOT_AISLE_WIDTH

    # Y positions: 4 racks per row, centered around Y=0
    rack_pitch = rack_width + RACK_GAP
    y_positions = []
    total_row_width = RACKS_PER_ROW * rack_width + (RACKS_PER_ROW - 1) * RACK_GAP
    y_start = -total_row_width / 2 + rack_width / 2
    for i in range(RACKS_PER_ROW):
        y_positions.append(y_start + i * rack_pitch)

    # Cable tray height: above rack tops + clearance
    cable_tray_z = rack_height + 0.3

    # Y extent of rack rows (for AC unit placement beyond the ends)
    y_min_rack = y_positions[0] - rack_width / 2
    y_max_rack = y_positions[-1] + rack_width / 2
    ac_y_offset = 0.5  # AC units 0.5m beyond the last rack

    print(f"\n[BuildScene] Computed layout:")
    print(f"  Row A X={row_a_x:.3f}, Row B X={row_b_x:.3f}, Row C X={row_c_x:.3f}")
    print(f"  Hot aisle 1 center X={hot_aisle_1_x:.3f}")
    print(f"  Hot aisle 2 center X={hot_aisle_2_x:.3f}")
    print(f"  Y positions: {[f'{y:.3f}' for y in y_positions]}")
    print(f"  Cable tray Z={cable_tray_z:.3f}")
    print(f"  Rack row Y range: [{y_min_rack:.3f}, {y_max_rack:.3f}]")

    # ==================================================================
    # Step 3: Place 12 server racks
    # ==================================================================
    print("\n[BuildScene] Placing 12 server racks")

    rack_configs = []
    rack_prim_paths = []

    # Row A: racks face +X (rotation 0)
    for i, y in enumerate(y_positions):
        rack_id = f"rack_{i + 1:02d}"
        cfg = {"id": rack_id, "position": [row_a_x, y, 0.0], "rotation_deg": 0, "row": "A", "aisle": "hot_1"}
        rack_configs.append(cfg)

    # Row B: racks face -X into hot aisle 1 (rotation 180)
    for i, y in enumerate(y_positions):
        rack_id = f"rack_{i + 5:02d}"
        cfg = {"id": rack_id, "position": [row_b_x, y, 0.0], "rotation_deg": 180, "row": "B", "aisle": "hot_1"}
        rack_configs.append(cfg)

    # Row C: racks face -X into hot aisle 2 (rotation 180)
    for i, y in enumerate(y_positions):
        rack_id = f"rack_{i + 9:02d}"
        cfg = {"id": rack_id, "position": [row_c_x, y, 0.0], "rotation_deg": 180, "row": "C", "aisle": "hot_2"}
        rack_configs.append(cfg)

    rows_group = {}
    for row_name in ["A", "B", "C"]:
        rows_group[row_name] = UsdGeom.Xform.Define(
            stage, f"/World/DataCenter/Row_{row_name}"
        )

    for cfg in rack_configs:
        rack_id = cfg["id"]
        pos = cfg["position"]
        rot = cfg["rotation_deg"]
        row = cfg["row"]

        prim_path = f"/World/DataCenter/Row_{row}/{rack_id}"
        rack_prim = stage.DefinePrim(prim_path, "Xform")
        rack_prim.GetReferences().AddReference(RACK_USD)
        # Do NOT SetInstanceable — RackVisualizer needs per-rack material overrides

        xf = UsdGeom.Xformable(rack_prim)
        xf.AddTranslateOp().Set(Gf.Vec3d(pos[0], pos[1], pos[2]))
        if rot != 0:
            xf.AddRotateZOp().Set(float(rot))

        rack_prim_paths.append(prim_path)
        print(f"  {rack_id}: pos=({pos[0]:.3f}, {pos[1]:.3f}, {pos[2]:.3f}), rot={rot}°")

    # ==================================================================
    # Step 4: PDUs at row ends
    # ==================================================================
    print("\n[BuildScene] Placing PDUs")
    UsdGeom.Xform.Define(stage, "/World/DataCenter/PDUs")

    pdu1 = stage.DefinePrim("/World/DataCenter/PDUs/PDU_01", "Xform")
    pdu1.GetReferences().AddReference(PDU_USD)
    pdu1.SetInstanceable(True)
    xf = UsdGeom.Xformable(pdu1)
    pdu1_pos = [row_a_x - rack_depth, y_max_rack + ac_y_offset, 0.0]
    xf.AddTranslateOp().Set(Gf.Vec3d(*pdu1_pos))
    print(f"  PDU_01: pos=({pdu1_pos[0]:.3f}, {pdu1_pos[1]:.3f}, {pdu1_pos[2]:.3f})")

    pdu2 = stage.DefinePrim("/World/DataCenter/PDUs/PDU_02", "Xform")
    pdu2.GetReferences().AddReference(PDU_USD)
    pdu2.SetInstanceable(True)
    xf = UsdGeom.Xformable(pdu2)
    pdu2_pos = [row_c_x + rack_depth, y_min_rack - ac_y_offset, 0.0]
    xf.AddTranslateOp().Set(Gf.Vec3d(*pdu2_pos))
    print(f"  PDU_02: pos=({pdu2_pos[0]:.3f}, {pdu2_pos[1]:.3f}, {pdu2_pos[2]:.3f})")

    # ==================================================================
    # Step 5: Cable trays overhead along each hot aisle
    # ==================================================================
    print("\n[BuildScene] Placing cable trays")
    UsdGeom.Xform.Define(stage, "/World/DataCenter/CableTrays")

    for i, aisle_x in enumerate([hot_aisle_1_x, hot_aisle_2_x]):
        tray_path = f"/World/DataCenter/CableTrays/Tray_{i:02d}"
        tray_prim = stage.DefinePrim(tray_path, "Xform")
        tray_prim.GetReferences().AddReference(CABLE_TRAY_USD)
        tray_prim.SetInstanceable(True)
        xf = UsdGeom.Xformable(tray_prim)
        xf.AddTranslateOp().Set(Gf.Vec3d(aisle_x, 0.0, cable_tray_z))
        print(f"  Tray_{i:02d}: pos=({aisle_x:.3f}, 0.0, {cable_tray_z:.3f})")

    # ==================================================================
    # Step 6: AC unit stand-ins at hot aisle ends, on the ground
    # ==================================================================
    print("\n[BuildScene] Placing AC unit stand-ins")
    UsdGeom.Xform.Define(stage, "/World/DataCenter/AC_Units")

    # AC material
    ac_mat_path = "/World/Looks/AC_Metal"
    ac_mat = UsdShade.Material.Define(stage, ac_mat_path)
    ac_shader = UsdShade.Shader.Define(stage, f"{ac_mat_path}/Shader")
    ac_shader.CreateIdAttr("UsdPreviewSurface")
    ac_shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(
        Gf.Vec3f(0.25, 0.28, 0.30)
    )
    ac_shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(0.6)
    ac_shader.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(0.8)
    ac_shader.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(
        Gf.Vec3f(0.1, 0.4, 0.8)
    )
    ac_mat.CreateSurfaceOutput().ConnectToSource(
        ac_shader.ConnectableAPI(), "surface"
    )

    # AC units at ends of each hot aisle, on the ground (Z = AC_HEIGHT/2 for cube center)
    ac_configs = [
        {
            "id": "ac_01",
            "position": [hot_aisle_1_x, y_max_rack + ac_y_offset + AC_DEPTH, AC_HEIGHT / 2],
            "direction": [0.0, -1.0, 0.0],
            "force_N": 6.0,
            "radius": 3.0,
        },
        {
            "id": "ac_02",
            "position": [hot_aisle_1_x, y_min_rack - ac_y_offset - AC_DEPTH, AC_HEIGHT / 2],
            "direction": [0.0, 1.0, 0.0],
            "force_N": 6.0,
            "radius": 3.0,
        },
        {
            "id": "ac_03",
            "position": [hot_aisle_2_x, y_max_rack + ac_y_offset + AC_DEPTH, AC_HEIGHT / 2],
            "direction": [0.0, -1.0, 0.0],
            "force_N": 6.0,
            "radius": 3.0,
        },
    ]

    for ac_cfg in ac_configs:
        ac_id = ac_cfg["id"]
        pos = ac_cfg["position"]
        ac_path = f"/World/DataCenter/AC_Units/{ac_id}"
        ac_cube = UsdGeom.Cube.Define(stage, ac_path)
        ac_cube.GetSizeAttr().Set(1.0)
        xf = UsdGeom.Xformable(ac_cube)
        xf.AddTranslateOp().Set(Gf.Vec3d(pos[0], pos[1], pos[2]))
        xf.AddScaleOp().Set(Gf.Vec3f(AC_WIDTH, AC_DEPTH, AC_HEIGHT))
        UsdShade.MaterialBindingAPI.Apply(ac_cube.GetPrim()).Bind(ac_mat)
        print(f"  {ac_id}: pos=({pos[0]:.3f}, {pos[1]:.3f}, {pos[2]:.3f})")

    # ==================================================================
    # Step 7: Save scene (Docker absolute paths)
    # ==================================================================
    output_dir = os.path.dirname(args.output)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    stage.GetRootLayer().Export(args.output)
    print(f"\n[BuildScene] Scene saved to {args.output}")

    # ==================================================================
    # Step 8: Save portable version (relative paths)
    # ==================================================================
    portable_dir = os.path.dirname(args.output_portable)
    if portable_dir:
        os.makedirs(portable_dir, exist_ok=True)

    # Read the exported USDA and replace absolute Docker paths with relative
    with open(args.output) as f:
        usda_content = f.read()

    usda_portable = usda_content.replace(
        "@/workspace/starlink/assets/", "@../assets/"
    )
    with open(args.output_portable, "w") as f:
        f.write(usda_portable)

    print(f"[BuildScene] Portable scene saved to {args.output_portable}")

    # ==================================================================
    # Step 9: Update rack_layout.yaml with computed positions
    # ==================================================================
    # Patrol waypoints through both hot aisles at drone cruise height (1.5m)
    patrol_y_start = y_min_rack - 0.5
    patrol_y_end = y_max_rack + 0.5

    layout_config = {
        "rack_dimensions": {
            "depth_m": round(float(rack_depth), 4),
            "width_m": round(float(rack_width), 4),
            "height_m": round(float(rack_height), 4),
            "note": "Queried from USD bounding box at build time",
        },
        "aisles": {
            "hot_aisle_width_m": HOT_AISLE_WIDTH,
            "cold_aisle_width_m": COLD_AISLE_WIDTH,
            "hot_aisle_1_center_x": round(float(hot_aisle_1_x), 4),
            "hot_aisle_2_center_x": round(float(hot_aisle_2_x), 4),
        },
        "racks": [
            {
                "id": c["id"],
                "position": [round(p, 4) for p in c["position"]],
                "rotation_deg": c["rotation_deg"],
                "row": c["row"],
                "aisle": c["aisle"],
            }
            for c in rack_configs
        ],
        "ac_units": [
            {
                "id": ac["id"],
                "position": [round(p, 4) for p in ac["position"]],
                "direction": ac["direction"],
                "force_N": ac["force_N"],
                "radius": ac["radius"],
            }
            for ac in ac_configs
        ],
        "patrol_waypoints": {
            "drone0": [
                [round(float(hot_aisle_1_x), 4), round(float(patrol_y_start), 4), 1.5],
                [round(float(hot_aisle_1_x), 4), round(float(patrol_y_end), 4), 1.5],
                [round(float(hot_aisle_2_x), 4), round(float(patrol_y_end), 4), 1.5],
                [round(float(hot_aisle_2_x), 4), round(float(patrol_y_start), 4), 1.5],
            ],
        },
        "thermal": {
            "anomaly_threshold_c": 85,
            "warning_threshold_c": 80,
            "hot_rack": "rack_11",
        },
    }

    with open(args.config_output, "w") as f:
        yaml.dump(layout_config, f, default_flow_style=False, sort_keys=False)

    print(f"[BuildScene] Config saved to {args.config_output}")

    # ==================================================================
    # Summary
    # ==================================================================
    print(f"\n[BuildScene] Summary:")
    print(f"  Rack size: {rack_depth:.3f} × {rack_width:.3f} × {rack_height:.3f} m")
    print(f"  12 racks placed (3 rows × 4)")
    print(f"  2 PDUs, 2 cable trays, 3 AC units")
    print(f"  Hot aisle 1 center: X={hot_aisle_1_x:.3f}")
    print(f"  Hot aisle 2 center: X={hot_aisle_2_x:.3f}")
    print(f"  Cable tray height: Z={cable_tray_z:.3f}")

    simulation_app.close()
    print("[BuildScene] Done.")


if __name__ == "__main__":
    main()
