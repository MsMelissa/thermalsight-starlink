# Day 5 Prompt Log — Thermal Field + MPC + Visual Validation

## Session Timeline

### Phase 1-3: Thermal Field + MPC + OODA Wiring (Successful)
- Implemented ThermalFieldNode: 12-rack stochastic thermal model
- Implemented AmbientTempNode: exterior temperature with 1.3x cooling boost
- Implemented ThermalMPCOptimizer: analytical cooling actions
- Wired INVESTIGATE phase to MPC: anomaly detection → cooling dispatch
- All 49 unit tests pass
- Headless validation confirms OODA cycle: PATROL → INVESTIGATE → RETURN

### Visual Validation Blocker: Docker Vulkan Limitation
- Attempted to run Isaac Sim GUI from Docker container
- Docker on WSL2 cannot render Vulkan surfaces — architectural limitation, not config issue
- Resolution: established dual-runtime pattern (Docker headless + Windows visual)

### Windows Visual Validation Setup
- Created scripts/starlink_windows.py — Windows-native launcher mirroring Docker version
- Created scripts/sync_to_windows.bat — robocopy from WSL2 to C:\starlink_win
- Created scenes/datacenter_v1_win.usda — Windows asset paths (C:/starlink_win/)
- Fixed YAML encoding: open() with encoding="utf-8" for Windows cp1252 compatibility
- Fixed rack USD 0.01 scale factor (cm→m) missing from exported USDA
- Fixed Row A/B rotation swap (USDA had 0°/180° when build script intended 180°/0°)
- Fixed investigate offset direction (inverted +/- logic)
- Fixed PDU orientation (added rotateX=-90 to stand upright)
- Fixed PDU positions to match build script intent
- Fixed initial drone spawn position to match patrol waypoints
- Visual validation confirmed: drone patrols, OODA fires, thermals work

### Collision Attempts — All Failed

**Attempt 1: PhysicsCollisionAPI on rack Xform prims**
- Applied `prepend apiSchemas = ["PhysicsCollisionAPI"]` to all 12 rack prims in USDA
- Result: Drone trapped at spawn, Z drift upward. Collision mesh generated at cm-scale (100x too large) because rack USD has metersPerUnit=0.01 and CollisionAPI generates collision from local-space geometry.
- Reverted.

**Attempt 2: Remove collision entirely, defer to Day 6**
- Removed CollisionAPI from USDA. Drone patrols correctly again.
- User rejected: "drone phasing through infrastructure invalidates simulation's physical credibility"

**Attempt 3: Invisible UsdGeom.Cube box proxies**
- Created 12 invisible Cube prims at rack YAML positions with CollisionAPI
- Sized to 1.07m x 0.6m x 2.0m (42U rack dimensions)
- Result: Collision boxes don't align with visual rack meshes because rack USD origin is at edge, not center. Drone pushed to Z=0 on contact.
- Also discovered: patrol route crosses Row B during aisle-to-aisle transit. Drone collides with Row B boxes even when path should clear rack ends.
- Fixed patrol waypoints from Y=+-1.5 to Y=+-1.8 for more clearance.
- Still failed: investigate phase causes drone to fly diagonally through Row B/C collision boxes.

**Attempt 4: Patrol altitude raise to 2.3m**
- Proposed raising patrol altitude above 2.0m rack tops
- User rejected: "thermal inspection drone must fly through aisles at rack height, not over racks"

**Attempt 5: Investigate approach direction fix**
- Changed Row C investigate offset from +1.0 to -1.0 (approach from Aisle 2, not beyond Row C)
- Used row field instead of rotation_deg for offset direction
- Patrol and investigate positions now all within patrol aisles
- Collision boxes still misaligned with visual meshes — drone still pushed to Z=0

**Final state: collision reverted, all box proxy code removed**
- Drone patrols correctly, OODA fires, investigate works — but no collision
- Deferred to Day 6 with clear root cause diagnosis

### Root Cause Analysis
1. Rack USD mesh origin is at one edge, not center. The prim translate position does not correspond to the visual center of the rendered rack mesh.
2. The build script (build_datacenter_scene.py) probes the actual bounding box with UsdGeom.BBoxCache inside Docker/Isaac Sim, but this probe cannot be run on Windows.
3. Without knowing the actual mesh extent relative to the prim origin, collision boxes placed at YAML positions are offset from where the racks visually render.
4. Day 6 must: (a) run bbox probe in Docker, (b) determine actual mesh offset, (c) reposition collision boxes or adjust YAML positions.

### Time Analysis
- Thermal model + MPC + OODA wiring: ~2 hours (successful)
- Windows visual validation setup: ~2 hours (successful, but many iteration cycles)
- Collision attempts: ~4 hours (all failed, deferred)
- Total session: ~8 hours

### Lessons Learned
1. Visual validation should happen EARLIER (Day 4, not Day 5). Scene geometry problems compound when discovered late.
2. Scene geometry (rack origin offsets, metersPerUnit) must be verified with bbox probes inside Docker BEFORE building collision or computing positions.
3. USD references with different metersPerUnit and CollisionAPI interact poorly — collision is generated from local-space geometry, not world-space.
4. Dual-runtime pattern (Docker headless + Windows visual) is essential and should be established early.
5. File encoding (utf-8 vs cp1252) is a cross-platform pitfall when syncing between WSL2 and Windows.
