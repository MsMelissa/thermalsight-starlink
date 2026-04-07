"""build_datacenter_scene.py — Programmatically assemble the data center USD scene.

Creates a 12-rack data center with hot/cold aisle layout, cable trays, PDUs,
AC unit stand-ins, industrial lighting, and a ground plane. Rack positions
are read from config/rack_layout.yaml. Assets are USD-referenced with instancing
to stay within the 20GB WSL2 RAM budget.

Usage (inside Docker):
    /isaac-sim/python.sh scripts/build_datacenter_scene.py
    /isaac-sim/python.sh scripts/build_datacenter_scene.py --headless

Output:
    scenes/datacenter_v1.usda
"""

import argparse
import os
import sys

import yaml

# ==============================================================================
# SimulationApp must be created before any Omniverse imports
# ==============================================================================
from isaacsim import SimulationApp

CONFIG = {"headless": True, "width": 1920, "height": 1080}


def parse_args():
    parser = argparse.ArgumentParser(description="Build datacenter scene")
    parser.add_argument("--headless", action="store_true", default=True)
    parser.add_argument(
        "--config",
        default="/workspace/starlink/config/rack_layout.yaml",
        help="Rack layout YAML",
    )
    parser.add_argument(
        "--output",
        default="/workspace/starlink/scenes/datacenter_v1.usda",
        help="Output scene path",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    CONFIG["headless"] = args.headless

    simulation_app = SimulationApp(launch_config=CONFIG)
    print("[BuildScene] SimulationApp initialized")

    # ---- Post-SimulationApp imports ----
    import omni.kit.commands
    import omni.usd
    from pxr import Gf, Kind, Sdf, Usd, UsdGeom, UsdLux, UsdPhysics, UsdShade

    # ---- Load rack layout config ----
    with open(args.config) as f:
        layout = yaml.safe_load(f)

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
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(1000)

    # Root prim
    root = UsdGeom.Xform.Define(stage, "/World")
    Usd.ModelAPI(root.GetPrim()).SetKind(Kind.Tokens.assembly)
    stage.SetDefaultPrim(root.GetPrim())

    dc = UsdGeom.Xform.Define(stage, "/World/DataCenter")

    # ==================================================================
    # Ground plane — simple large quad with physics collision
    # ==================================================================
    print("[BuildScene] Creating ground plane")
    ground = UsdGeom.Mesh.Define(stage, "/World/GroundPlane")
    ground.CreatePointsAttr(
        [
            Gf.Vec3f(-20, -20, 0),
            Gf.Vec3f(20, -20, 0),
            Gf.Vec3f(20, 20, 0),
            Gf.Vec3f(-20, 20, 0),
        ]
    )
    ground.CreateFaceVertexCountsAttr([4])
    ground.CreateFaceVertexIndicesAttr([0, 1, 2, 3])
    ground.CreateNormalsAttr([Gf.Vec3f(0, 0, 1)] * 4)
    ground.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
    UsdPhysics.CollisionAPI.Apply(ground.GetPrim())

    # Ground material — dark concrete look via OmniPBR
    ground_mat_path = "/World/Looks/GroundConcrete"
    ground_mat = UsdShade.Material.Define(stage, ground_mat_path)
    ground_shader = UsdShade.Shader.Define(stage, f"{ground_mat_path}/Shader")
    ground_shader.CreateIdAttr("UsdPreviewSurface")
    ground_shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(
        Gf.Vec3f(0.18, 0.18, 0.18)
    )
    ground_shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(0.9)
    ground_mat.CreateSurfaceOutput().ConnectToSource(
        ground_shader.ConnectableAPI(), "surface"
    )
    UsdShade.MaterialBindingAPI.Apply(ground.GetPrim()).Bind(ground_mat)

    # ==================================================================
    # Server Racks — 12 instanced references
    # ==================================================================
    print("[BuildScene] Placing 12 server racks")
    rows_group = {}
    for row_name in ["A", "B", "C"]:
        rows_group[row_name] = UsdGeom.Xform.Define(
            stage, f"/World/DataCenter/Row_{row_name}"
        )

    rack_prim_paths = []
    for rack_cfg in layout["racks"]:
        rack_id = rack_cfg["id"]
        pos = rack_cfg["position"]
        rot = rack_cfg["rotation_deg"]
        row = rack_cfg["row"]

        prim_path = f"/World/DataCenter/Row_{row}/{rack_id}"
        rack_prim = stage.DefinePrim(prim_path, "Xform")
        rack_prim.GetReferences().AddReference(RACK_USD)

        # NOTE: Do NOT SetInstanceable(True) on racks — RackVisualizer needs
        # to override per-rack materials for thermal color feedback. Instanced
        # prims are immutable from outside. PDUs and cable trays can stay
        # instanceable since they don't need runtime material changes.

        xform = UsdGeom.Xformable(rack_prim)
        xform.AddTranslateOp().Set(Gf.Vec3d(pos[0], pos[1], pos[2]))
        if rot != 0:
            xform.AddRotateZOp().Set(float(rot))

        rack_prim_paths.append(prim_path)
        print(f"  {rack_id}: pos={pos}, rot={rot}°")

    # ==================================================================
    # PDUs — 2 units at row ends
    # ==================================================================
    print("[BuildScene] Placing PDUs")
    pdus_group = UsdGeom.Xform.Define(stage, "/World/DataCenter/PDUs")

    # PDU at Row A end (near Y=+1.5)
    pdu1 = stage.DefinePrim("/World/DataCenter/PDUs/PDU_01", "Xform")
    pdu1.GetReferences().AddReference(PDU_USD)
    pdu1.SetInstanceable(True)
    xf = UsdGeom.Xformable(pdu1)
    xf.AddTranslateOp().Set(Gf.Vec3d(-0.8, 1.5, 0.0))

    # PDU at Row C end (near Y=-1.5)
    pdu2 = stage.DefinePrim("/World/DataCenter/PDUs/PDU_02", "Xform")
    pdu2.GetReferences().AddReference(PDU_USD)
    pdu2.SetInstanceable(True)
    xf = UsdGeom.Xformable(pdu2)
    xf.AddTranslateOp().Set(Gf.Vec3d(5.0, -1.5, 0.0))

    # ==================================================================
    # Cable trays — overhead along each aisle
    # ==================================================================
    print("[BuildScene] Placing cable trays")
    trays_group = UsdGeom.Xform.Define(stage, "/World/DataCenter/CableTrays")

    # Cable tray is ~3m long (299cm). Place one above each hot aisle.
    tray_positions = [
        (1.035, 0.0, 2.3, 0),  # Above hot aisle 1
        (3.105, 0.0, 2.3, 0),  # Above hot aisle 2
    ]
    for i, (tx, ty, tz, rot) in enumerate(tray_positions):
        tray_path = f"/World/DataCenter/CableTrays/Tray_{i:02d}"
        tray_prim = stage.DefinePrim(tray_path, "Xform")
        tray_prim.GetReferences().AddReference(CABLE_TRAY_USD)
        tray_prim.SetInstanceable(True)
        xf = UsdGeom.Xformable(tray_prim)
        xf.AddTranslateOp().Set(Gf.Vec3d(tx, ty, tz))
        if rot != 0:
            xf.AddRotateZOp().Set(float(rot))

    # ==================================================================
    # AC Unit stand-ins — box geometry at hot aisle ends
    # ==================================================================
    print("[BuildScene] Placing AC unit stand-ins")
    ac_group = UsdGeom.Xform.Define(stage, "/World/DataCenter/AC_Units")

    # AC material — dark metal with subtle emissive grate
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

    for ac_cfg in layout["ac_units"]:
        ac_id = ac_cfg["id"]
        pos = ac_cfg["position"]
        ac_path = f"/World/DataCenter/AC_Units/{ac_id}"

        ac_cube = UsdGeom.Cube.Define(stage, ac_path)
        ac_cube.GetSizeAttr().Set(1.0)
        xf = UsdGeom.Xformable(ac_cube)
        xf.AddTranslateOp().Set(Gf.Vec3d(pos[0], pos[1], pos[2]))
        xf.AddScaleOp().Set(Gf.Vec3f(1.0, 0.5, 1.5))

        UsdShade.MaterialBindingAPI.Apply(ac_cube.GetPrim()).Bind(ac_mat)
        print(f"  {ac_id}: pos={pos}")

    # ==================================================================
    # Lighting — overhead fluorescent feel
    # ==================================================================
    print("[BuildScene] Creating lights")

    # Main overhead distant light (simulates ceiling fluorescents)
    overhead = UsdLux.DistantLight.Define(stage, "/World/Lights/Overhead")
    overhead.CreateIntensityAttr(3000)
    overhead.CreateAngleAttr(2.0)
    overhead.CreateColorAttr(Gf.Vec3f(0.95, 0.95, 1.0))
    xf = UsdGeom.Xformable(overhead)
    xf.AddRotateXOp().Set(-75.0)

    # Fill light from side
    fill = UsdLux.DistantLight.Define(stage, "/World/Lights/Fill")
    fill.CreateIntensityAttr(1000)
    fill.CreateAngleAttr(5.0)
    fill.CreateColorAttr(Gf.Vec3f(0.9, 0.92, 1.0))
    xf = UsdGeom.Xformable(fill)
    xf.AddRotateXOp().Set(-45.0)
    xf.AddRotateZOp().Set(30.0)

    # Aisle strip lights — rect lights along each hot aisle at ceiling height
    for i, x_pos in enumerate([1.035, 3.105]):
        strip = UsdLux.RectLight.Define(
            stage, f"/World/Lights/AisleStrip_{i:02d}"
        )
        strip.CreateIntensityAttr(500)
        strip.CreateWidthAttr(0.3)
        strip.CreateHeightAttr(3.0)
        strip.CreateColorAttr(Gf.Vec3f(1.0, 0.98, 0.95))
        xf = UsdGeom.Xformable(strip)
        xf.AddTranslateOp().Set(Gf.Vec3d(x_pos, 0.0, 2.5))
        xf.AddRotateXOp().Set(90.0)

    # ==================================================================
    # Physics scene (gravity)
    # ==================================================================
    physics_scene = UsdPhysics.Scene.Define(stage, "/World/PhysicsScene")
    physics_scene.CreateGravityDirectionAttr(Gf.Vec3f(0, 0, -1))
    physics_scene.CreateGravityMagnitudeAttr(9.81)

    # ==================================================================
    # Save scene
    # ==================================================================
    output_dir = os.path.dirname(args.output)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    stage.GetRootLayer().Export(args.output)
    print(f"[BuildScene] Scene saved to {args.output}")

    # Print hierarchy summary
    print("\n[BuildScene] Stage hierarchy:")
    for prim in stage.Traverse():
        depth = len(prim.GetPath().pathString.split("/")) - 2
        indent = "  " * depth
        print(f"  {indent}{prim.GetName()} ({prim.GetTypeName()})")
        if depth > 3:
            break

    print(f"\n[BuildScene] Rack prim paths for RackVisualizer:")
    for p in rack_prim_paths:
        print(f"  {p}")

    simulation_app.close()
    print("[BuildScene] Done.")


if __name__ == "__main__":
    main()
