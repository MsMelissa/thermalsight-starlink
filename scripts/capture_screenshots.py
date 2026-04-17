"""capture_screenshots.py — Capture 3 portfolio-quality screenshots of the datacenter scene.

Loads the datacenter scene, applies thermal emissive colors to racks (simulating
a snapshot in time from the StubThermalField), positions cameras for 3 shots,
and saves PNGs to docs/screenshots/.

Requires a working Vulkan/RTX renderer. Run natively in WSL2 (not Docker) or
on Windows via Omniverse Kit for full rendering support.

Usage:
    # Native WSL2 (Isaac Sim pip install):
    python scripts/capture_screenshots.py

    # Docker (if Vulkan is fixed):
    /isaac-sim/python.sh scripts/capture_screenshots.py

    # Custom scene path:
    python scripts/capture_screenshots.py --scene scenes/datacenter_v1_portable.usda
"""

import argparse
import math
import os
import sys

from isaacsim import SimulationApp

CONFIG = {
    "headless": True,
    "width": 1920,
    "height": 1080,
    "renderer": "RayTracedLighting",
    "anti_aliasing": "FXAA",
}


def parse_args():
    parser = argparse.ArgumentParser(description="Capture datacenter screenshots")
    parser.add_argument(
        "--scene",
        default="scenes/datacenter_v1_portable.usda",
        help="Path to datacenter USD scene",
    )
    parser.add_argument(
        "--output-dir",
        default="docs/screenshots",
        help="Output directory for PNGs",
    )
    parser.add_argument(
        "--warmup-frames",
        type=int,
        default=60,
        help="Frames to render before capture (lets lighting converge)",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    simulation_app = SimulationApp(launch_config=CONFIG)
    print("[Capture] SimulationApp initialized")

    # Post-SimulationApp imports
    import numpy as np
    import omni.kit.app
    import omni.usd
    from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdShade

    # ---- Load scene ----
    scene_path = os.path.abspath(args.scene)
    print(f"[Capture] Loading scene: {scene_path}")
    omni.usd.get_context().open_stage(scene_path)

    # Let the stage fully load
    for _ in range(10):
        simulation_app.update()

    stage = omni.usd.get_context().get_stage()

    # ---- Apply thermal emissive colors to racks ----
    # Simulate a snapshot where racks show varying temperatures:
    # Row A (rack_01-04): cool to warm (25-45C → blue to green)
    # Row B (rack_05-08): warm to hot (40-60C → green to yellow)
    # Row C (rack_09-12): hot to critical (55-72C → yellow to red)
    # This gives a full color ramp across the scene for the portfolio shot.

    RAMP = [
        (20.0, Gf.Vec3f(0.0, 0.0, 1.0)),  # blue
        (35.0, Gf.Vec3f(0.0, 1.0, 0.0)),  # green
        (50.0, Gf.Vec3f(1.0, 1.0, 0.0)),  # yellow
        (65.0, Gf.Vec3f(1.0, 0.0, 0.0)),  # red
    ]

    def temp_to_color(temp):
        if temp <= RAMP[0][0]:
            return RAMP[0][1]
        if temp >= RAMP[-1][0]:
            return RAMP[-1][1]
        for i in range(len(RAMP) - 1):
            t0, c0 = RAMP[i]
            t1, c1 = RAMP[i + 1]
            if t0 <= temp <= t1:
                t = (temp - t0) / (t1 - t0)
                return c0 * (1 - t) + c1 * t
        return RAMP[-1][1]

    # Temperature assignments for visual variety
    rack_temps = {
        "rack_01": 25,
        "rack_02": 30,
        "rack_03": 38,
        "rack_04": 42,
        "rack_05": 45,
        "rack_06": 50,
        "rack_07": 55,
        "rack_08": 58,
        "rack_09": 60,
        "rack_10": 63,
        "rack_11": 68,
        "rack_12": 72,
    }

    rows = {
        "rack_01": "A",
        "rack_02": "A",
        "rack_03": "A",
        "rack_04": "A",
        "rack_05": "B",
        "rack_06": "B",
        "rack_07": "B",
        "rack_08": "B",
        "rack_09": "C",
        "rack_10": "C",
        "rack_11": "C",
        "rack_12": "C",
    }

    print("[Capture] Applying thermal emissive colors to racks")
    for rack_id, temp in rack_temps.items():
        row = rows[rack_id]
        prim_path = f"/World/DataCenter/Row_{row}/{rack_id}"
        prim = stage.GetPrimAtPath(prim_path)
        if not prim.IsValid():
            print(f"  WARNING: {prim_path} not found")
            continue

        color = temp_to_color(temp)
        mat_path = f"/World/Looks/RackThermal_{rack_id}"
        mat = UsdShade.Material.Define(stage, mat_path)
        shader = UsdShade.Shader.Define(stage, f"{mat_path}/Shader")
        shader.CreateIdAttr("UsdPreviewSurface")
        shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(
            Gf.Vec3f(0.15, 0.15, 0.15)
        )
        shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(0.7)
        shader.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(0.5)
        shader.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(color)
        mat.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
        UsdShade.MaterialBindingAPI.Apply(prim).Bind(mat)
        print(
            f"  {rack_id}: {temp}C → ({color[0]:.2f}, {color[1]:.2f}, {color[2]:.2f})"
        )

    simulation_app.update()

    # ---- Define 3 camera positions ----
    # Scene center is roughly at (2.07, 0, 1.0)
    cameras = [
        {
            "name": "day4_wide_shot",
            "desc": "Full data center from above at ~45 deg",
            "position": Gf.Vec3d(2.07, -6.0, 6.0),
            "target": Gf.Vec3d(2.07, 0.0, 0.5),
        },
        {
            "name": "day4_drone_eye",
            "desc": "Drone height (1.5m), looking down hot aisle 1 toward AC unit",
            "position": Gf.Vec3d(1.035, -1.8, 1.5),
            "target": Gf.Vec3d(1.035, 2.0, 1.0),
        },
        {
            "name": "day4_thermal_detail",
            "desc": "Close-up of Row C racks showing blue-to-red gradient",
            "position": Gf.Vec3d(3.0, 0.0, 1.2),
            "target": Gf.Vec3d(4.14, 0.0, 1.0),
        },
    ]

    # ---- Create output directory ----
    os.makedirs(args.output_dir, exist_ok=True)

    # ---- Capture each shot ----
    for cam_cfg in cameras:
        name = cam_cfg["name"]
        print(f"\n[Capture] Setting up: {cam_cfg['desc']}")

        # Create or reuse a camera prim
        cam_path = f"/World/Cameras/{name}"
        cam_prim = UsdGeom.Camera.Define(stage, cam_path)

        # Compute camera transform (look-at)
        pos = cam_cfg["position"]
        target = cam_cfg["target"]
        forward = target - pos
        forward_len = forward.GetLength()
        if forward_len > 1e-6:
            forward = forward / forward_len

        # Build rotation from look-at
        up = Gf.Vec3d(0, 0, 1)
        right = Gf.Cross(forward, up)
        right_len = right.GetLength()
        if right_len > 1e-6:
            right = right / right_len
        else:
            right = Gf.Vec3d(1, 0, 0)
        actual_up = Gf.Cross(right, forward)

        # Camera in USD looks down -Z, so we build the matrix accordingly
        mat = Gf.Matrix4d()
        mat.SetRow(0, Gf.Vec4d(right[0], right[1], right[2], 0))
        mat.SetRow(1, Gf.Vec4d(actual_up[0], actual_up[1], actual_up[2], 0))
        mat.SetRow(2, Gf.Vec4d(-forward[0], -forward[1], -forward[2], 0))
        mat.SetRow(3, Gf.Vec4d(pos[0], pos[1], pos[2], 1))

        xform = UsdGeom.Xformable(cam_prim)
        xform.ClearXformOpOrder()
        xform.AddTransformOp().Set(mat)

        # Set camera properties
        cam_prim.GetFocalLengthAttr().Set(24.0)
        cam_prim.GetClippingRangeAttr().Set(Gf.Vec2f(0.1, 100.0))

        simulation_app.update()

        # Set viewport to this camera
        try:
            import omni.kit.viewport.utility as vp_util

            vp_api = vp_util.get_active_viewport()
            vp_api.set_active_camera(cam_path)
        except Exception as e:
            print(f"  WARNING: Could not set viewport camera: {e}")

        # Warm up renderer (let lighting and materials converge)
        print(f"  Rendering {args.warmup_frames} warmup frames...")
        for _ in range(args.warmup_frames):
            simulation_app.update()

        # Capture
        output_path = os.path.join(args.output_dir, f"{name}.png")
        try:
            import omni.renderer_capture

            cap = omni.renderer_capture.acquire_renderer_capture_interface()
            cap.capture_next_frame_swapchain(output_path)
            simulation_app.update()
            print(f"  Saved: {output_path}")
        except Exception:
            # Fallback: try the viewport capture API
            try:
                from omni.kit.viewport.utility import capture_viewport_to_file

                capture_viewport_to_file(vp_api, output_path)
                for _ in range(5):
                    simulation_app.update()
                print(f"  Saved (viewport capture): {output_path}")
            except Exception as e2:
                print(f"  FAILED to capture: {e2}")
                print(f"  (Vulkan/RTX renderer may not be available)")

    print("\n[Capture] Done.")
    simulation_app.close()


if __name__ == "__main__":
    main()
