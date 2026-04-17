"""build_datacenter_scene.py — Assemble data center CONTENTS as a USD layer.

Creates ONLY the data center contents (racks, PDUs, cable trays, AC stand-ins,
materials). Does NOT create ground plane, lighting, physics scene, or environment
shell — those are provided by the Pegasus Warehouse environment at runtime.

Queries actual rack bounding box AND the asset's metersPerUnit to correctly
convert dimensions before computing layout spacing.

Usage (inside Docker):
    /isaac-sim/python.sh scripts/build_datacenter_scene.py

Output:
    scenes/datacenter_v1.usda          (absolute Docker paths)
    scenes/datacenter_v1_portable.usda (relative paths for native viewing)
    config/rack_layout.yaml            (updated with computed positions)
"""

import argparse
import os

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


# ---------------------------------------------------------------------------
# Layout parameters (meters)
# ---------------------------------------------------------------------------
HOT_AISLE_WIDTH = 1.0  # between rack fronts across hot aisle (equal aisles)
COLD_AISLE_WIDTH = 1.0  # between rack backs across cold aisle (equal aisles)
RACK_GAP = 0.05  # gap between adjacent racks in a row (Y-axis)
RACKS_PER_ROW = 4

# AC unit stand-in dimensions (meters)
AC_WIDTH = 0.8  # X extent
AC_DEPTH = 0.4  # Y extent
AC_HEIGHT = 1.8  # Z extent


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

    # ---- Create new stage (meters) ----
    stage = omni.usd.get_context().get_stage()
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)

    root = UsdGeom.Xform.Define(stage, "/World")
    Usd.ModelAPI(root.GetPrim()).SetKind(Kind.Tokens.assembly)
    stage.SetDefaultPrim(root.GetPrim())

    UsdGeom.Xform.Define(stage, "/World/DataCenter")

    # ==================================================================
    # Step 1: Query actual rack dimensions + detect metersPerUnit
    # ==================================================================
    print("[BuildScene] Querying rack asset metersPerUnit and bounding box...")

    # Check the asset's own metersPerUnit to detect cm vs m authoring
    rack_asset_stage = Usd.Stage.Open(RACK_USD)
    asset_meters_per_unit = UsdGeom.GetStageMetersPerUnit(rack_asset_stage)
    print(f"  Rack asset metersPerUnit: {asset_meters_per_unit}")
    del rack_asset_stage  # close it

    # Load a probe rack on our meters stage to get the bbox in stage units
    probe_path = "/World/_RackProbe"
    probe_prim = stage.DefinePrim(probe_path, "Xform")
    probe_prim.GetReferences().AddReference(RACK_USD)
    simulation_app.update()
    simulation_app.update()

    bbox_cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default"])
    rack_bbox = bbox_cache.ComputeWorldBound(probe_prim)
    # ComputeAlignedRange() applies the transform matrix → world-space AABB
    rack_range = rack_bbox.ComputeAlignedRange()
    raw_size = rack_range.GetSize()
    raw_min = rack_range.GetMin()
    raw_max = rack_range.GetMax()
    raw_center = (raw_min + raw_max) / 2.0

    # The probe prim has no scale (it was added as a raw reference on a
    # meters stage). The bbox is in asset units (cm). Convert to meters.
    scale = asset_meters_per_unit  # e.g. 0.01 for cm-authored assets
    rack_depth = float(raw_size[0]) * scale  # X extent in meters
    rack_width = float(raw_size[1]) * scale  # Y extent in meters
    rack_height = float(raw_size[2]) * scale  # Z extent in meters

    # Origin-to-center offset in meters (for the unscaled, unrotated probe).
    # At rot=0° with scale applied, visual_center = prim_origin + offset_rot0.
    # At rot=180°, the X and Y components flip sign.
    bbox_offset_x = float(raw_center[0]) * scale
    bbox_offset_y = float(raw_center[1]) * scale
    bbox_offset_z = float(raw_center[2]) * scale
    # rot=0°:   offset = (bbox_offset_x, bbox_offset_y, bbox_offset_z)
    # rot=180°: offset = (-bbox_offset_x, -bbox_offset_y, bbox_offset_z)

    print(
        f"  Raw bbox size: {raw_size[0]:.1f} × {raw_size[1]:.1f} × {raw_size[2]:.1f} (asset units)"
    )
    print(
        f"  Converted to meters: {rack_depth:.3f}m (depth) × {rack_width:.3f}m (width) × {rack_height:.3f}m (height)"
    )
    print(
        f"  BBox center offset (rot=0°): ({bbox_offset_x:.4f}, {bbox_offset_y:.4f}, {bbox_offset_z:.4f})"
    )

    # Clean up probe
    stage.RemovePrim(probe_path)
    simulation_app.update()

    # Also query cable tray dimensions
    ct_asset_stage = Usd.Stage.Open(CABLE_TRAY_USD)
    ct_scale = UsdGeom.GetStageMetersPerUnit(ct_asset_stage)
    del ct_asset_stage

    # ==================================================================
    # Step 2: Compute layout from actual meter dimensions
    # ==================================================================
    # Rack orientation: At rotation 0°, the rack's FRONT faces -X, BACK faces +X.
    # (Confirmed by GUI: rotation 0° shows rear cooler/pipes toward +X)
    #
    # Desired aisle pattern (viewed from above, X increases to the right):
    #   Row_A front → [HOT AISLE] ← Row_B front | Row_B back → [COLD AISLE] ← Row_C back | Row_C front →
    #
    # Rotations:
    #   Row A: 180° → front faces +X (toward hot aisle)
    #   Row B: 0°   → front faces -X (toward hot aisle), back faces +X (toward cold aisle)
    #   Row C: 180° → back faces -X (toward cold aisle), front faces +X (outward)

    row_a_x = 0.0
    # Row A front edge at +X: row_a_x + rack_depth/2
    # Row B front edge at -X: row_b_x - rack_depth/2
    # Hot aisle = gap between: (row_b_x - rack_depth/2) - (row_a_x + rack_depth/2) = HOT_AISLE_WIDTH
    row_b_x = rack_depth + HOT_AISLE_WIDTH  # Row B center

    # Row B back edge at +X: row_b_x + rack_depth/2
    # Row C back edge at -X: row_c_x - rack_depth/2
    # Cold aisle = gap: (row_c_x - rack_depth/2) - (row_b_x + rack_depth/2) = COLD_AISLE_WIDTH
    row_c_x = row_b_x + rack_depth + COLD_AISLE_WIDTH  # Row C center

    # Hot aisle centers (for drone patrol and AC placement)
    hot_aisle_1_x = (
        row_a_x + rack_depth / 2 + row_b_x - rack_depth / 2
    ) / 2  # midpoint
    hot_aisle_2_x = row_c_x + rack_depth / 2 + HOT_AISLE_WIDTH / 2  # beyond Row C front

    # Y positions: 4 racks per row, centered around Y=0
    rack_pitch = rack_width + RACK_GAP
    total_row_width = RACKS_PER_ROW * rack_width + (RACKS_PER_ROW - 1) * RACK_GAP
    y_start = -total_row_width / 2 + rack_width / 2
    y_positions = [y_start + i * rack_pitch for i in range(RACKS_PER_ROW)]

    # Cable tray: just above rack tops
    cable_tray_z = rack_height + 0.3

    # Rack row Y extents
    y_min_rack = y_positions[0] - rack_width / 2
    y_max_rack = y_positions[-1] + rack_width / 2
    ac_y_offset = 0.3  # AC units just beyond last rack

    print(f"\n[BuildScene] Computed layout (all in meters):")
    print(
        f"  Row A X={row_a_x:.3f} (rot=180°), Row B X={row_b_x:.3f} (rot=0°), Row C X={row_c_x:.3f} (rot=180°)"
    )
    print(f"  Hot aisle 1 center X={hot_aisle_1_x:.3f} (between A and B)")
    print(f"  Hot aisle 2 center X={hot_aisle_2_x:.3f} (beyond C front)")
    print(f"  Y positions: {[f'{y:.3f}' for y in y_positions]}")
    print(f"  Cable tray Z={cable_tray_z:.3f}")

    # Since asset is in cm but our stage is in meters, we need to apply
    # a scale transform on each referenced prim to convert cm → m.
    # The scale factor is asset_meters_per_unit (e.g. 0.01 for cm assets).
    prim_scale = Gf.Vec3f(scale, scale, scale)
    print(f"  Prim scale factor: {scale} (applied to all referenced assets)")

    # ==================================================================
    # Step 3: Place 12 server racks
    # ==================================================================
    print(f"\n[BuildScene] Placing 12 server racks")

    rack_configs = []

    # Row A: rotation 180° (front faces +X toward hot aisle 1)
    for i, y in enumerate(y_positions):
        rack_configs.append(
            {
                "id": f"rack_{i + 1:02d}",
                "position": [row_a_x, y, 0.0],
                "rotation_deg": 180,
                "row": "A",
                "aisle": "hot_1",
            }
        )

    # Row B: rotation 0° (front faces -X toward hot aisle 1, back faces +X toward cold aisle)
    for i, y in enumerate(y_positions):
        rack_configs.append(
            {
                "id": f"rack_{i + 5:02d}",
                "position": [row_b_x, y, 0.0],
                "rotation_deg": 0,
                "row": "B",
                "aisle": "hot_1",
            }
        )

    # Row C: rotation 180° (back faces -X toward cold aisle, front faces +X toward hot aisle 2)
    for i, y in enumerate(y_positions):
        rack_configs.append(
            {
                "id": f"rack_{i + 9:02d}",
                "position": [row_c_x, y, 0.0],
                "rotation_deg": 180,
                "row": "C",
                "aisle": "hot_2",
            }
        )

    for row_name in ["A", "B", "C"]:
        UsdGeom.Xform.Define(stage, f"/World/DataCenter/Row_{row_name}")

    rack_prim_paths = []
    for cfg in rack_configs:
        rack_id = cfg["id"]
        vis_center = cfg["position"]  # desired visual center
        rot = cfg["rotation_deg"]
        row = cfg["row"]

        # Compute prim translate from visual center by subtracting bbox offset.
        # rot=0°:   offset = (bbox_offset_x, bbox_offset_y, 0)  [Z handled by floor]
        # rot=180°: offset = (-bbox_offset_x, -bbox_offset_y, 0) [X,Y flip sign]
        if rot == 0:
            prim_x = vis_center[0] - bbox_offset_x
            prim_y = vis_center[1] - bbox_offset_y
        else:  # 180°
            prim_x = vis_center[0] + bbox_offset_x  # minus negative = plus
            prim_y = vis_center[1] + bbox_offset_y

        prim_path = f"/World/DataCenter/Row_{row}/{rack_id}"
        rack_prim = stage.DefinePrim(prim_path, "Xform")
        rack_prim.GetReferences().AddReference(RACK_USD)
        # Collision handled by runtime box colliders (starlink_standalone.py)

        xf = UsdGeom.Xformable(rack_prim)
        xf.AddTranslateOp().Set(Gf.Vec3d(prim_x, prim_y, 0.0))
        if rot != 0:
            xf.AddRotateZOp().Set(float(rot))
        xf.AddScaleOp().Set(prim_scale)

        rack_prim_paths.append(prim_path)
        print(
            f"  {rack_id}: visual=({vis_center[0]:.3f}, {vis_center[1]:.3f}), "
            f"prim=({prim_x:.4f}, {prim_y:.4f}), rot={rot}°"
        )

    # ==================================================================
    # Step 4: PDUs at row ends, standing on ground
    # ==================================================================
    print(f"\n[BuildScene] Placing PDUs at row ends")
    UsdGeom.Xform.Define(stage, "/World/DataCenter/PDUs")

    pdu_y_pos = y_max_rack + rack_width / 2 + 0.2  # just beyond last rack
    pdu_y_neg = y_min_rack - rack_width / 2 - 0.2

    for i, (px, py, label) in enumerate(
        [
            (row_a_x, pdu_y_pos, "Row A end (+Y)"),
            (row_c_x, pdu_y_neg, "Row C end (-Y)"),
        ]
    ):
        pdu_prim = stage.DefinePrim(f"/World/DataCenter/PDUs/PDU_{i + 1:02d}", "Xform")
        pdu_prim.GetReferences().AddReference(PDU_USD)
        xf = UsdGeom.Xformable(pdu_prim)
        xf.AddTranslateOp().Set(Gf.Vec3d(px, py, 0.0))
        xf.AddRotateXOp().Set(-90.0)
        xf.AddScaleOp().Set(prim_scale)
        print(f"  PDU_{i + 1:02d}: pos=({px:.3f}, {py:.3f}, 0.0) — {label}")

    # ==================================================================
    # Step 5: Cable trays overhead along each hot aisle
    # ==================================================================
    print(f"\n[BuildScene] Placing cable trays at Z={cable_tray_z:.3f}m")
    UsdGeom.Xform.Define(stage, "/World/DataCenter/CableTrays")

    ct_prim_scale = Gf.Vec3f(ct_scale, ct_scale, ct_scale)
    for i, aisle_x in enumerate([hot_aisle_1_x, hot_aisle_2_x]):
        tray_path = f"/World/DataCenter/CableTrays/Tray_{i:02d}"
        tray_prim = stage.DefinePrim(tray_path, "Xform")
        tray_prim.GetReferences().AddReference(CABLE_TRAY_USD)
        tray_prim.SetInstanceable(True)
        xf = UsdGeom.Xformable(tray_prim)
        xf.AddTranslateOp().Set(Gf.Vec3d(aisle_x, 0.0, cable_tray_z))
        xf.AddScaleOp().Set(ct_prim_scale)
        print(f"  Tray_{i:02d}: pos=({aisle_x:.3f}, 0.0, {cable_tray_z:.3f})")

    # ==================================================================
    # Step 6: AC unit stand-ins at hot aisle ends, on ground
    # ==================================================================
    print(f"\n[BuildScene] Placing AC unit stand-ins")
    UsdGeom.Xform.Define(stage, "/World/DataCenter/AC_Units")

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
    ac_mat.CreateSurfaceOutput().ConnectToSource(ac_shader.ConnectableAPI(), "surface")

    ac_y_end_pos = y_max_rack + ac_y_offset + AC_DEPTH
    ac_y_end_neg = y_min_rack - ac_y_offset - AC_DEPTH

    ac_configs = [
        {
            "id": "ac_01",
            "position": [hot_aisle_1_x, ac_y_end_pos, AC_HEIGHT / 2],
            "direction": [0.0, -1.0, 0.0],
            "force_N": 6.0,
            "radius": 3.0,
        },
        {
            "id": "ac_02",
            "position": [hot_aisle_1_x, ac_y_end_neg, AC_HEIGHT / 2],
            "direction": [0.0, 1.0, 0.0],
            "force_N": 6.0,
            "radius": 3.0,
        },
        {
            "id": "ac_03",
            "position": [hot_aisle_2_x, ac_y_end_pos, AC_HEIGHT / 2],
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
    # Step 7: Save scenes
    # ==================================================================
    for d in [os.path.dirname(args.output), os.path.dirname(args.output_portable)]:
        if d:
            os.makedirs(d, exist_ok=True)

    stage.GetRootLayer().Export(args.output)
    print(f"\n[BuildScene] Scene saved to {args.output}")

    with open(args.output) as f:
        usda_content = f.read()
    with open(args.output_portable, "w") as f:
        f.write(usda_content.replace("@/workspace/starlink/assets/", "@../assets/"))
    print(f"[BuildScene] Portable scene saved to {args.output_portable}")

    # ==================================================================
    # Step 8: Update rack_layout.yaml
    # ==================================================================
    patrol_y_start = y_min_rack - 0.5
    patrol_y_end = y_max_rack + 0.5

    layout_config = {
        "rack_dimensions": {
            "depth_m": round(rack_depth, 4),
            "width_m": round(rack_width, 4),
            "height_m": round(rack_height, 4),
            "asset_meters_per_unit": asset_meters_per_unit,
            "bbox_offset_rot0": [
                round(bbox_offset_x, 4),
                round(bbox_offset_y, 4),
                round(bbox_offset_z, 4),
            ],
            "bbox_offset_rot180": [
                round(-bbox_offset_x, 4),
                round(-bbox_offset_y, 4),
                round(bbox_offset_z, 4),
            ],
            "note": "Queried from USD bounding box via probe_rack_bbox.py, converted to meters",
        },
        "aisles": {
            "aisle_width_m": HOT_AISLE_WIDTH,
            "aisle_1_center_x": round(hot_aisle_1_x, 4),
            "aisle_2_center_x": round(hot_aisle_2_x, 4),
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
                [round(hot_aisle_1_x, 4), round(patrol_y_start, 4), 1.5],
                [round(hot_aisle_1_x, 4), round(patrol_y_end, 4), 1.5],
                [round(hot_aisle_2_x, 4), round(patrol_y_end, 4), 1.5],
                [round(hot_aisle_2_x, 4), round(patrol_y_start, 4), 1.5],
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
    print(f"\n{'=' * 60}")
    print(f"[BuildScene] SUMMARY")
    print(f"{'=' * 60}")
    print(
        f"  Asset metersPerUnit: {asset_meters_per_unit} ({'centimeters' if asset_meters_per_unit < 0.1 else 'meters'})"
    )
    print(
        f"  Rack (meters): {rack_depth:.3f}m deep × {rack_width:.3f}m wide × {rack_height:.3f}m tall"
    )
    print(f"  Prim scale applied: {scale}")
    print(f"  Row A: X={row_a_x:.3f}, rot=180° (front → +X)")
    print(f"  Row B: X={row_b_x:.3f}, rot=0°   (front → -X)")
    print(f"  Row C: X={row_c_x:.3f}, rot=180° (front → +X)")
    print(f"  Hot aisle 1: X={hot_aisle_1_x:.3f} (width={HOT_AISLE_WIDTH}m)")
    print(f"  Hot aisle 2: X={hot_aisle_2_x:.3f} (width={HOT_AISLE_WIDTH}m)")
    print(f"  Cold aisle:  between B and C (width={COLD_AISLE_WIDTH}m)")
    print(f"  Cable trays: Z={cable_tray_z:.3f}m")
    print(f"  Patrol waypoints Y range: [{patrol_y_start:.3f}, {patrol_y_end:.3f}]")
    print(f"{'=' * 60}")

    simulation_app.close()
    print("[BuildScene] Done.")


if __name__ == "__main__":
    main()
