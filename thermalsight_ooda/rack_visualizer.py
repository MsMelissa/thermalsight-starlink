"""RackVisualizer — Temperature-driven emissive material color on server racks.

Updates rack OmniPBR material emissive color at ~1Hz to visualize temperature
via a 4-stop color ramp:
    20C (cold)  → blue   (0.0, 0.0, 1.0)
    35C (warm)  → green  (0.0, 1.0, 0.0)
    50C (hot)   → yellow (1.0, 1.0, 0.0)
    65C+ (crit) → red    (1.0, 0.0, 0.0)

Uses UsdPreviewSurface emissiveColor for portability (works in both RTX and
Storm renderers). OmniPBR.mdl emissive_color is set as an override when
available inside Isaac Sim.
"""

from pxr import Gf, Sdf, UsdShade


class RackVisualizer:
    """Maps rack temperatures to emissive material colors in Isaac Sim."""

    # Color ramp stops: (temp_C, R, G, B)
    _RAMP = [
        (20.0, 0.0, 0.0, 1.0),  # blue
        (35.0, 0.0, 1.0, 0.0),  # green
        (50.0, 1.0, 1.0, 0.0),  # yellow
        (65.0, 1.0, 0.0, 0.0),  # red
    ]

    def __init__(self, stage, rack_prim_paths):
        """Create thermal emissive materials and bind them to rack prims.

        Args:
            stage: Usd.Stage — the active USD stage.
            rack_prim_paths: list[str] — USD prim paths for each rack.
        """
        self._stage = stage
        self._shaders = {}  # rack_id → UsdShade.Shader

        for prim_path in rack_prim_paths:
            prim = stage.GetPrimAtPath(prim_path)
            if not prim.IsValid():
                print(f"[RackViz] WARNING: prim not found: {prim_path}")
                continue

            # Derive rack_id from prim name (e.g., "/World/DataCenter/Row_A/rack_01" → "rack_01")
            rack_id = prim.GetName()
            mat_path = f"/World/Looks/RackThermal_{rack_id}"

            # Create UsdPreviewSurface material with emissive channel
            mat = UsdShade.Material.Define(stage, mat_path)
            shader = UsdShade.Shader.Define(stage, f"{mat_path}/Shader")
            shader.CreateIdAttr("UsdPreviewSurface")
            shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(
                Gf.Vec3f(0.15, 0.15, 0.15)
            )
            shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(0.7)
            shader.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(0.5)
            shader.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(
                Gf.Vec3f(0.0, 0.0, 1.0)  # start blue (cold)
            )
            mat.CreateSurfaceOutput().ConnectToSource(
                shader.ConnectableAPI(), "surface"
            )

            # Bind material to rack prim
            binding_api = UsdShade.MaterialBindingAPI.Apply(prim)
            binding_api.Bind(mat)

            self._shaders[rack_id] = shader
            print(f"[RackViz] Bound thermal material to {rack_id}")

    def update_rack_temperature(self, rack_id, temperature_celsius):
        """Update emissive color for a rack based on its temperature.

        Args:
            rack_id: str — rack identifier (e.g., "rack_01").
            temperature_celsius: float — current rack temperature.
        """
        shader = self._shaders.get(rack_id)
        if shader is None:
            return

        r, g, b = self._temperature_to_color(temperature_celsius)
        shader.GetInput("emissiveColor").Set(Gf.Vec3f(r, g, b))

    def update_all(self, temperatures):
        """Update all rack colors from a temperature dict.

        Args:
            temperatures: dict[str, float] — {rack_id: temp_celsius}.
        """
        for rack_id, temp in temperatures.items():
            self.update_rack_temperature(rack_id, temp)

    @classmethod
    def _temperature_to_color(cls, temp):
        """Piecewise linear interpolation across the 4-stop color ramp.

        Args:
            temp: float — temperature in Celsius.

        Returns:
            tuple[float, float, float] — (R, G, B) in [0, 1].
        """
        ramp = cls._RAMP

        # Clamp below minimum
        if temp <= ramp[0][0]:
            return (ramp[0][1], ramp[0][2], ramp[0][3])

        # Clamp above maximum
        if temp >= ramp[-1][0]:
            return (ramp[-1][1], ramp[-1][2], ramp[-1][3])

        # Find the two stops to interpolate between
        for i in range(len(ramp) - 1):
            t0, r0, g0, b0 = ramp[i]
            t1, r1, g1, b1 = ramp[i + 1]
            if t0 <= temp <= t1:
                t = (temp - t0) / (t1 - t0)
                r = r0 + t * (r1 - r0)
                g = g0 + t * (g1 - g0)
                b = b0 + t * (b1 - b0)
                return (r, g, b)

        # Fallback (shouldn't reach here)
        return (1.0, 0.0, 0.0)
