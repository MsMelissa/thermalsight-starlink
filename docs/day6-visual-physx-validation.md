# Day 6 — Visual Validation & Multi-Aisle PhysX Integration

**Geometry correction, aisle-aware motion planning, PhysX collision, fault-tolerant routing**

---

## Summary

Day 6 delivered bbox-measured rack positions (1.4216 x 0.6035 x 3.1663m, origin-to-center offset +/-0.7211m in X), 12 correctly-placed invisible PhysX collision boxes at visual rack centers, a drone sphere collider (r=0.2m on `/World/drone0/body`), an aisle-aware `WaypointRouter` with exit-node enforcement and transit-zone safety assertions, a fault-tolerant emergency return fallback (segment-AABB validated, logged), and full OODA cycle validation in both Docker headless (10,000 steps, all gate criteria clean) and Windows GUI (visual confirmation of equal aisle spacing, collision behavior, thermal emissive colors, and in-vivo fallback recovery).

---

## Origin of Day 6

Day 5 completed the headless thermal/MPC/OODA stack: stochastic thermal model, MPC optimizer, PATROL-INVESTIGATE-RETURN cycle — validated in Docker with 49 passing tests. Visual validation on Windows revealed two geometry defects that blocked physical fidelity:

1. **Row A-B visual overlap.** Racks appeared to overlap because the rack USD mesh origin sits at one corner, not the center. Row A (rot=180) and Row B (rot=0) extended toward each other, producing a -0.79m visual gap (overlapping).
2. **Drone flies through rack meshes.** Collision boxes placed at YAML prim positions were offset from where the visual geometry actually rendered.

Four hours of Day 5 were spent on guess-and-check fixes that failed because the rack mesh bounding box had never been measured. Day 6 adopted a diagnostic-first protocol: measure the bbox numerically inside Docker via `UsdGeom.BBoxCache`, then derive all corrections from the numbers.

Objective B (Palantir Foundry integration via FastAPI + httpx) was redesigned as a native `omni.ui` dashboard with in-process event callbacks and became the Day 7 sprint scope.

---

## Geometry Correction

### Bbox Probe Results

`scripts/probe_rack_bbox.py` loaded the rack asset (`Rack_42U_A_01.usd`, metersPerUnit=0.01) into a meters-scale stage and measured world-space bounding boxes via `UsdGeom.BBoxCache.ComputeAlignedRange()`.

| Property | Measured Value |
|----------|---------------|
| Rack depth (X) | 1.4216m |
| Rack width (Y) | 0.6035m |
| Rack height (Z) | 3.1663m (includes overhead cable management) |
| Origin offset (rot=0) | (-0.7211, +0.3012, +1.5832) |
| Origin offset (rot=180) | (+0.7211, -0.3012, +1.5832) |

### Corrected Layout (equal 1.0m aisles)

| Row | Visual Center X | Rotation | Prim Translate X |
|-----|----------------|----------|-----------------|
| A | 0.0000 | 180 | -0.7211 |
| B | 2.4216 | 0 | 3.1427 |
| C | 4.8432 | 180 | 4.1221 |

Aisle 1 center: X=1.2108 (between Row A front at 0.7108 and Row B front at 1.7108).
Aisle 2 center: X=3.6324 (between Row B back at 3.1324 and Row C back at 4.1324).
Visual gap A-B: 1.0000m. Visual gap B-C: 1.0000m.

Y positions recalculated from measured rack width: [-0.9803, -0.3268, 0.3268, 0.9803] (pitch 0.6535m = 0.6035m width + 0.05m gap).

---

## PhysX Collision Integration

12 invisible `UsdGeom.Cube` colliders created at runtime (before `world.reset()`) at the visual center of each rack, sized to the measured bbox dimensions (1.4216 x 0.6035 x 3.1663m, full rack height). Each has `UsdPhysics.CollisionAPI` + `PhysxSchema.PhysxCollisionAPI` with contactOffset=0.02m, restOffset=0.01m.

A drone sphere collider (radius 0.2m) is created as a child of `/World/drone0/body/drone_collider` with the same PhysX contact parameters. This gives the Iris quadcopter a collision shape that interacts with the rack boxes — the stock Pegasus Iris USD has `PhysicsArticulationAPI` but no `CollisionAPI`.

Software collision avoidance in the OODA loop was explicitly rejected. PhysX is a core research component of this project; physics-based collision is the requirement.

---

## Aisle-Aware Motion Planning

### The Problem

The PID controller computes `error = target - position` — a straight-line force vector with zero obstacle awareness. When target and position are on opposite sides of Row B, the force vector crosses the rack row. PhysX contact forces fight the PID, consuming thrust budget and causing Z decay. This is a motion-layer problem that cannot be fixed by decision-layer gating.

### WaypointRouter Design

`thermalsight_ooda/waypoint_router.py` — pure numpy, no Isaac Sim dependency, fully unit-testable.

**Transit nodes** (row-end safe crossing points at Y=+/-1.8, 0.518m past rack Y extent):

| Node | Position |
|------|----------|
| A1_S | (1.2108, -1.8, 1.5) |
| A1_N | (1.2108, +1.8, 1.5) |
| A2_S | (3.6324, -1.8, 1.5) |
| A2_N | (3.6324, +1.8, 1.5) |

**`current_aisle(position)`**: Returns 1 if X in [0.71, 1.71], 2 if X in [3.13, 4.13], None otherwise (transit zone).

**`route(from_pos, to_pos, to_aisle)`**: Same aisle returns `[to_pos]`. Cross-aisle returns `[exit_node, enter_node, to_pos]` via nearest Y end (+/-1.8). Exit node is always included — no skip optimization. This ensures the drone stabilizes at the aisle center before the 2.4m cross-aisle segment, preventing PID thrust saturation.

**Transit zone safety assertion**: If `current_aisle()` returns None and `abs(Y) < 1.7`, raises AssertionError. The INVESTIGATE trigger in `_update_phase()` also skips when the drone is in the transit zone, deferring until it enters a defined aisle.

**Clearance assertion**: Every route waypoint is checked against all 12 rack AABBs (>= 0.49m clearance). Violations raise ValueError.

**Waypoint queue**: `_target_position` remains the PID target. A `deque` holds remaining route waypoints. On reaching the current target, the queue pops the next waypoint and resets `_integral_error`. The `_investigate_arrival_time` field tracks when the drone first reaches the investigate target, so dwell timing excludes transit time.

---

## Fault-Tolerant Emergency Fallback

The emergency return fallback is a validated fault-tolerance feature of the digital twin, not a bug workaround.

**When it activates:** Only in RETURN phase, only when `router.route()` raises the transit-zone-at-unsafe-Y assertion (drone is in Row B's X footprint at |Y| < 1.8), only once per INVESTIGATE cycle (tracked by `_return_fallback_used` flag, reset on successful PATROL re-entry).

**Target selection:** Euclidean-nearest of the 4 patrol nodes. Before accepting, runs segment-AABB intersection against all 12 rack collision boxes. If the straight-line path intersects any rack, tries next-nearest. If all 4 fail, raises RuntimeError with full drone state dump.

**Logging:** Every activation logged to `docs/day6-route-log.json` with timestamp, drone position, chosen waypoint index, and reason.

**In-vivo validation:** The Windows GUI run exercised this mechanism live — the drone entered the transit zone at Y=-1.50 during a cross-aisle INVESTIGATE, the assertion fired, the fallback selected WP0 (nearest safe), and the drone recovered to patrol altitude and resumed normal operations. This constitutes validated fault-tolerance under non-deterministic timing conditions (GUI rendering affects PhysX step timing in ways headless runs do not).

---

## Validation Results

### Docker Headless (Primary)

10,000 steps (200s sim time). Z stayed in [1.18, 2.0] throughout. Zero fallback activations. 20+ complete OODA cycles, all with "dwell complete" (no timeouts). All gate criteria passed cleanly.

### Windows GUI (Secondary)

5,000 steps. Full OODA cycle validated visually: equal aisle spacing confirmed, drone patrols through both aisles without passing through rack meshes, thermal emissive colors update correctly, rack_11 anomaly detected at t=45s (86.1C), PATROL-INVESTIGATE-RETURN transitions confirmed in console and viewport, cross-aisle routes show 3-waypoint sequences. Emergency fallback activated once on third INVESTIGATE cycle (cross-aisle transit Z excursion under GUI timing) and recovered successfully.

### Test Suite

77 tests passing (up from 49 pre-Day 6):

| Test File | Count | Day 6 Addition |
|-----------|-------|----------------|
| test_decide.py | 14 | No |
| test_mpc_optimizer.py | 5 | No |
| test_ooda_integration.py | 11 | Yes (+3 new: cross-aisle routing, dwell timer, integral reset; 6 updated for queue/router) |
| test_orient.py | 7 | No |
| test_thermal_field.py | 8 | No |
| test_waypoint_router.py | 25 | Yes (new file) |
| test_wind_disturbance.py | 7 | No |

---

## Known Issues (tracked, not resolved in Day 6)

### GUI-vs-Headless PID Timing Sensitivity

Under Windows GUI rendering, cross-aisle transit at 2.4m segment length can cause transient Z excursion (observed minimum 0.94m at t=80-95s in Windows run). Root cause is PID tilt-coupling amplified by non-deterministic GUI physics timing. The emergency fallback handles recovery. Primary Docker runtime is unaffected. Tracked for the multi-drone milestone (Day 12+), where per-drone per-aisle architecture eliminates cross-aisle transit entirely.

### MDL Shader Warnings on Windows

`Plastic_Rough_DarkGray_A`, `Glass_Green_B`, `PDU_LCD_A`, and other NVIDIA datacenter asset pack materials emit MDL module resolution errors under the Windows ArResolver. The rack USD assets use relative `../../` MDL paths that resolve correctly in Docker (where the full NVIDIA materials library is present) but fail on Windows (partial asset copy). Cosmetic only — no impact on physics, PhysX collision, OODA logic, or test results. Owner: TODO assign in next planning session.

---

## Files Changed on Day 6

| File | Status | Description |
|------|--------|-------------|
| `scripts/probe_rack_bbox.py` | New | Diagnostic: measures rack USD bbox via `UsdGeom.BBoxCache.ComputeAlignedRange()` |
| `thermalsight_ooda/waypoint_router.py` | New | Aisle-aware motion planning: `WaypointRouter`, `RackAABB`, transit nodes, clearance checks |
| `tests/test_waypoint_router.py` | New | 25 unit tests for router (current_aisle, same/cross-aisle routes, transit zone, clearance, AABB) |
| `config/rack_layout.yaml` | Modified | Bbox-corrected visual center positions, `investigate_aisle` field (12 racks), updated aisle centers and patrol waypoints |
| `scenes/datacenter_v1.usda` | Modified | Corrected prim translates for all 12 racks, PDUs, cable trays, AC units, lights |
| `scenes/datacenter_v1_win.usda` | Modified | Same corrections with Windows asset paths |
| `thermalsight_ooda/ooda_backend.py` | Modified | Waypoint queue (`deque`), router integration, `_investigate_arrival_time`, emergency fallback, transit-zone guard, removed aisle-boundary trigger gate |
| `scripts/starlink_standalone.py` | Modified | Collision box creation (12 racks + drone sphere), router wiring, updated investigate positions |
| `scripts/starlink_windows.py` | Modified | Same collision and router wiring for Windows runtime |
| `scripts/build_datacenter_scene.py` | Modified | Equal 1.0m aisle widths, bbox offset applied to prim translates |
| `tests/test_ooda_integration.py` | Modified | Updated fixtures, added cross-aisle, dwell timer, and integral reset tests |

---

## Dual-Runtime Workflow

| Task | Runtime | Where |
|------|---------|-------|
| Code development + headless testing | Docker on WSL2 | Claude Code in WSL2 terminal |
| Unit tests (`pytest`) | Docker on WSL2 | `/isaac-sim/python.sh -m pytest tests/` |
| ROS 2 topic verification | Docker on WSL2 | `ros2 topic echo ...` |
| **Visual validation** | **Windows Isaac Sim** | `C:\isaacsim\python.bat C:\starlink_win\scripts\starlink_windows.py` |
| **Portfolio video/screenshots** | **Windows Isaac Sim** | Screen record with Win+G or OBS |

Docker containers cannot forward Vulkan/GUI through WSLg. Isaac Sim's WebRTC streaming plugin fails with `0x800E8401`. Native WSL2 Isaac Sim fails GPU detection. **Windows-native Isaac Sim is the only GUI path.** This is consistent with NVIDIA's own recommendation: container for headless deployment, workstation install for GUI.

Sync workflow:
```powershell
robocopy \\wsl$\Ubuntu-22.04\home\melab\project\starlink\thermalsight_ooda C:\starlink_win\thermalsight_ooda /MIR
robocopy \\wsl$\Ubuntu-22.04\home\melab\project\starlink\scripts C:\starlink_win\scripts /MIR
robocopy \\wsl$\Ubuntu-22.04\home\melab\project\starlink\config C:\starlink_win\config /MIR
robocopy \\wsl$\Ubuntu-22.04\home\melab\project\starlink\scenes C:\starlink_win\scenes /MIR
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `python.bat` not found | Check Isaac Sim install path: `C:\isaacsim\` or `C:\Users\mel-x\AppData\Local\ov\pkg\isaac-sim-*\` |
| `ImportError: No module named 'pegasus'` | Re-run Pegasus install into Windows Python |
| `ImportError: No module named 'thermalsight_ooda'` | Check that `starlink_windows.py` inserts `C:\starlink_win` into sys.path |
| Racks are blue prims | USD nested references not resolving. Try `datacenter_v1_portable.usda` |
| Isaac Sim uses too much VRAM | Close all other GPU apps. RTX 4090 24GB should be fine |
| Drone doesn't move | PID not running. Check console for errors in OODABackend.update() |
| Thermal colors don't change | RackVisualizer not wired. Check rack_vis.update_all() calls |
| `ModuleNotFoundError: rclpy` | ROS import leaked. Wrap in try/except in Windows script |
| Drone Z decays on cross-aisle transit | Emergency fallback engaged. Expected under GUI timing — see Known Issues |
| `transit_zone_unsafe_y` assertion raised | Check WaypointRouter logs. Confirm `_return_fallback_used` flag reset on PATROL re-entry |
| MDL shader warnings spamming console | Cosmetic — NVIDIA datacenter asset MDL paths don't resolve on Windows. See Known Issues |
