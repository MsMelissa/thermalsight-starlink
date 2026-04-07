# Day 4 — Data Center Scene + AC Wind + Thermal Visualization

**Date:** 2026-04-07
**Session:** Scene construction (A) + Wind disturbance (B) + Thermal feedback + metrics (C)

## Prompts

1. **Day 4 kick-off:** Full prompt with asset strategy, layout spec, wind model, rack visualizer, PUE metrics
2. **Asset discovery:** Explored NVIDIA datacenter pack structure — found deep nesting at `Assets/DigitalTwin/Assets/Datacenter/`
3. **Selective copy decision:** User rejected full /mnt/c/ volume mount (9P I/O penalty from Day 1 risk register). Traced USD reference tree (MDL→textures) and copied 244MB vs 17GB
4. **Scene builder:** `build_datacenter_scene.py` — 12 racks, PDUs, cable trays, AC stand-ins, lights
5. **Wind disturbance:** `ACWindZone` (linear falloff + Gaussian turbulence) + `WindDisturbanceManager`
6. **Rack visualizer:** OmniPBR emissive color ramp (blue 20C → red 65C)
7. **Metrics:** `StubThermalField` (sinusoidal cycling) + `DataCenterMetrics` (PUE + utilization ramp)

## Key Decisions

- **USD references not open_stage:** `open_stage()` segfaults OmniGraph in headless-no-Vulkan. Used `AddReference()` instead.
- **No rack instancing:** `SetInstanceable(True)` prevents per-rack material overrides. Removed for racks needing thermal color feedback.
- **Wind via `vehicle.apply_force()`:** Applied to Pegasus rigid body `/body`, not as PID setpoint offset. PID rejects disturbance.
- **Force_N=6.0 (not 8.0):** Conservative start for PID rejection testing.
- **Patrol waypoints from YAML:** Loaded from `rack_layout.yaml` at runtime, not hardcoded.

## Bugs Encountered

1. **`GetString()` → `pathString`:** pxr.Sdf.Path API difference in Isaac Sim 5.1 bundled USD
2. **World invalidated by open_stage:** Stage replacement destroys World._scene. Fixed by loading scene before World creation, then by switching to AddReference entirely.
3. **open_stage segfault:** Crash in `omni.graph.image.core` during stage replacement without Vulkan GPU foundation. Root cause: OmniGraph execution pipeline needs GPU for image node processing.
4. **Instanceable prims:** `SetInstanceable(True)` on racks prevented RackVisualizer from binding thermal materials.
5. **Prim path nesting:** USD reference default prim becomes the reference root — children at `/World/Ref/DataCenter/...` not `/World/Ref/World/DataCenter/...`.

## Validation Output (1000-step headless run)

```
[Wind] AC zone 'ac_01' at [1.035, 2.0, 1.0], F=6.0N, R=3.0m
[Wind] AC zone 'ac_02' at [1.035, -2.0, 1.0], F=6.0N, R=3.0m
[Wind] AC zone 'ac_03' at [3.105, 2.0, 1.0], F=6.0N, R=3.0m
[RackViz] Bound thermal material to rack_01 ... rack_12 (all 12)
[t=5.0s]  PUE=1.18 | Util=0.45 | rack_12=59.2C (WARM)
[t=10.0s] PUE=1.17 | Util=0.50 | rack_08=54.3C (WARM)
[t=15.0s] PUE=1.16 | Util=0.55 | rack_02=58.9C (WARM)
[t=20.0s] PUE=1.15 | Util=0.60 | rack_08=54.4C (WARM)
[OODABackend] Flight log saved (999 samples)
```

## Files Created

- `scripts/build_datacenter_scene.py`
- `scenes/datacenter_v1.usda`
- `config/rack_layout.yaml`
- `thermalsight_ooda/wind_disturbance.py`
- `thermalsight_ooda/rack_visualizer.py`
- `thermalsight_ooda/datacenter_metrics.py`
- `tests/test_wind_disturbance.py` (9 tests)

## Files Modified

- `scripts/starlink_standalone.py` — scene loading, wind, thermal loop, metrics
- `thermalsight_ooda/ooda_backend.py` — wind_manager parameter, apply_force in update()
- `docker-compose.yml` — assets volume mount
- `.gitignore` — assets/ directory
- `CLAUDE.md` — Day 4 state

## Test Results

27/27 pass (18 existing + 9 new wind tests)

## Deferred

- Screenshots — Vulkan unavailable in headless Docker (infra, not code)
- PhysX GPU solver — falls back to CPU (physics works correctly)
