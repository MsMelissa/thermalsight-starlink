# Project Starlink — CLAUDE.md

## Project Identity
- Enterprise digital twin: Autonomous drone fleet for Stargate-class data center thermal monitoring
- **ThermalSight:** Internal product name for the thermal monitoring intelligence stack (thermalsight_ooda/, thermalsight_agent/)
- Foundation codebase for HelioViews.ai commercial platform
- Author: Mel Torres | CMU 12-831 graduate + HelioViews.ai founder
- Built on NVIDIA Isaac Sim 5.1.0 + Pegasus v5.1.0 + Cesium 0.27.0 + NeMo Agent Toolkit 1.5 + Palantir Foundry

## Why Pegasus
- Isaac Sim's native quadcopter USD is a MESH — it does NOT fly without a dynamics engine
- Pegasus v5.1.0 provides: thrust model (F = k_f * omega^2), rotor mixing matrix, aerodynamic drag, PhysX force application
- Our OODABackend extends Pegasus's Backend class to inject OODA decision logic into the physics loop
- Without Pegasus (or equivalent), drones fall under gravity and do not fly
- BSD-3 licensed, maintained until 2027, Isaac Sim 5.1.0 compatible
- Pegasus is infrastructure (like PhysX for physics). Our value is the OODA/NeMo/Palantir stack on top.

## Architecture
- Isaac Sim 5.1.0 on Ubuntu 22.04 (Docker container via WSL2 on local RTX 4090, or DGX Cloud)
- NOT using Omniverse Launcher (deprecated October 2025)
- Install via: pip install isaacsim==5.1.0.0 (Python 3.11 venv) or NGC container nvcr.io/nvidia/isaac-sim:5.1.0
- Pegasus v5.1.0 cloned as git submodule in deps/
- Cesium for Omniverse 0.27.0 (requires Kit 107.3, bundled with Isaac Sim 5.1.0)
- ROS 2 Jazzy (bundled with Isaac Sim 5.1.0 at /isaac-sim/exts/isaacsim.ros2.bridge/jazzy/)
- NOTE: System Jazzy (Python 3.12) is incompatible with Isaac Sim's Python 3.11 — use bundled rclpy only
- NeMo Agent Toolkit 1.5.x for LLM-driven fleet coordination
- Palantir Foundry Developer Tier (real REST API + OAuth 2.0) with FastAPI mock fallback
- Docker Engine in WSL2 (NOT Docker Desktop) with nvidia-container-toolkit for GPU passthrough

## Version Locks (Do Not Change Without Explicit Discussion)
- Isaac Sim: 5.1.0 (pip) | Omniverse Kit: 107.3 (bundled) | PhysX: 5.4 (bundled)
- Pegasus Simulator: v5.1.0 (git tag)
- Cesium for Omniverse: 0.27.0
- ROS 2: Jazzy Jalisco (bundled rclpy, Python 3.11) | Python: 3.11 | Ubuntu: 22.04 LTS
- NeMo Agent Toolkit: 1.5.x
- NVIDIA Driver: 581.95+ | GPU: RTX 4090

## NOT Used
- Omniverse Launcher (deprecated Oct 2025)
- Isaac Sim 6.0 (Early Developer Release only — not production ready)
- MEGA Multi-Robot Fleet Blueprint (not yet available — "Notify When Available")
- OmniDrones (stuck on Isaac Sim 4.1, not compatible)
- Docker Desktop (licensing restrictions for commercial use)
- Pegasus ROS2Backend (ABI crash — system Jazzy Python 3.12 vs bundled Python 3.11; use OmniGraph instead)

## Drone Fleet — Phased Approach
- Phase 1: 1 drone patrolling 1 aisle (validate end-to-end before scaling)
- Phase 2: 3 drones, 3 aisles (add each drone incrementally after Phase 1 works)
- Each drone: Iris quadcopter (Pegasus) + camera + RTX LiDAR + IMU
- Each drone namespaced: /drone0/*, /drone1/*, /drone2/*
- Pegasus OODABackend handles flight dynamics. OmniGraph ROS 2 publishers handle telemetry to WSL2.
- Pegasus ROS2Backend DISABLED — ABI crash from mixed system/bundled Jazzy shared libraries (Day 2 finding)

## Scene: Mock Stargate Data Center
- 12 NVIDIA 42U server racks from datacenter asset pack (selectively copied, 244MB on WSL2 native FS)
- 3 rows × 4 racks, hot/cold aisle layout (rack_layout.yaml defines all positions)
- Scene built by scripts/build_datacenter_scene.py → scenes/datacenter_v1.usda
- Scene loaded as USD reference (NOT open_stage — crashes OmniGraph without Vulkan)
- Racks visualize temperature via OmniPBR emissive color ramp (blue 20C → green 35C → yellow 50C → red 65C)
- 3 AC unit stand-ins (box geometry) at hot aisle ends — visual anchors for wind force cones
- 2 PDUs at row ends, 2 overhead cable trays, overhead + aisle strip lighting
- Geospatially placed at Abilene, TX (32.4487N, 99.7331W) via Cesium for Omniverse
- Ambient temperature sensor on exterior wall (>100F triggers preemptive cooling boost)

## OODA Decision Layers (Three Timescales)
1. PID Flight Controller (50Hz, reactive): Per-drone position tracking. Cost: J = sum(p_t - p_ref)^2 + lambda(u_t)^2
2. MPC Thermal Optimizer (on-event, predictive): Per-rack cooling optimization. Cost: J = sum(T_t - T_set)^2 + R(delta_q_t)^2
3. NeMo Agent (0.2Hz, strategic): Fleet-level mission planning via LLM tool calling. 7 registered tools.

## Palantir Integration
- Primary: Palantir Foundry Developer Tier (free account) — REST API with OAuth 2.0
- Ontology: ServerRack, InspectionDrone, ThermalAlert, CoolingAction object types
- Fallback: FastAPI mock server on localhost:8000
- Dual-path client tries real Foundry first, falls back to mock automatically

## Thermal Logic
- 12 racks with independent stochastic thermal models
- Rack_C3 trends toward 90C after 30s (the "hot rack" for demo narrative)
- Anomaly threshold: 85C -> triggers INVESTIGATE phase
- Ambient sensor: if exterior > 100F -> 1.3x cooling multiplier to ALL racks
- Status levels: normal (<80C), warning (80-85C), anomaly (>85C)

## Wind Disturbance Model
- 3 AC zones defined in config/rack_layout.yaml (position, direction, force_N, radius)
- ACWindZone: directional force cone, linear falloff with distance, Gaussian turbulence (σ=0.3)
- WindDisturbanceManager: loads zones from YAML, computes net force at drone position
- Force applied via Pegasus vehicle.apply_force("/body") — external disturbance on rigid body
- PID controller rejects this disturbance to maintain patrol trajectory
- Force_N=6.0, radius=3.0m (conservative start; increase for harder rejection testing)

## Success Criteria
- Trajectory overshoot < 5%
- Settling time < 2.0s after disturbance
- Thermal anomaly recall > 95% for temps > 85C
- OODA loop latency < 20ms (PID layer)
- Palantir alert latency < 1 second
- NeMo Agent dispatch accuracy > 90%
- Isaac Sim RTF > 0.8 with 1 drone, > 0.6 with 3

## Conventions
- Start every Claude Code session with: "Read CLAUDE.md"
- Docker-first development (Dockerfile in repo root)
- Commit at every natural stopping point with descriptive messages
- ruff format + ruff check on all Python files
- Log every Claude Code prompt to docs/prompt-log/
- Prefer runtime verification over assumptions about topic names, message types, file paths
- Start with 1 drone. Add fleet ONLY after single-drone end-to-end works.
- Test Palantir real integration early. Fall back to mock immediately if blocked.

## ROS 2 Bridge Architecture (Day 2)
- Extension: isaacsim.ros2.bridge-4.12.4 (bundled Jazzy, Python 3.11)
- RMW: rmw_fastrtps_cpp | Domain ID: 0
- All ROS 2 publishing via OmniGraph action graphs (NOT Pegasus ROS2Backend)
- Required env vars: ROS_DISTRO=jazzy, RMW_IMPLEMENTATION=rmw_fastrtps_cpp, LD_LIBRARY_PATH includes bundled Jazzy libs
- starlink_standalone.py strips system Jazzy Python 3.12 from sys.path to prevent ABI crashes
- OmniGraph publishers: /clock, /drone0/odom, /tf (verified Day 2)
- Pending publishers (Day 3+): /drone0/camera/image_raw, /drone0/lidar/points, /drone0/imu

## Dashboard Architecture (Day 7 — Pandora-hybrid)
- Three-process operator demo: Isaac Sim (Windows) + FastAPI bridge (WSL) + React/Vite dashboard (WSL), Chrome on Windows.
- **Event producer:** `thermalsight_ooda/event_emitter.py` — EventEmitter appends JSONL with `{event_type, payload}` wire format matching `omni.kit.livestream.messaging-1.1.1`. Rotates existing non-empty file to timestamped backup on Isaac Sim launch.
- **Hook sites:** `thermalsight_ooda/ooda_backend.py` — OODABackend takes `event_emitter=None` kwarg; emits `thermal_alert` + `agent_diagnostic` + `phase_change` at PATROL→INVESTIGATE, `phase_change` at every `_transition_to()`, `telemetry` at 2 Hz via sim-time delta gate.
- **Wire format (frozen):** 4 event types — `thermal_alert` (ThermalAlert asdict), `phase_change` (from/to/reason/ooda_cycle_id), `telemetry` (position + hot_rack + current_aisle + phase at 0.5 s cadence), `agent_diagnostic` (state, with Day 8 fields `null` in Phase 2 scaffold).
- **Bridge:** `palantir_integration/event_service.py` — FastAPI SSE on :8100. `/events/stream` + `/health`. Rotation-aware tail: inode check (ext4/tmpfs) + size-shrink check (WSL v9fs where NTFS reuses inode across rename+recreate at same path). Initial open seeks to EOF; reopen-on-rotation seeks to beginning to replay events written in detection window.
- **Frontend:** `webapp/` — React 19 + TypeScript (strict) + Vite 8. Single `useEventStream` hook owns all state via `useReducer`, prop-drilled to six panels. CORS allows `localhost:5173`/`127.0.0.1:5173` only. Vite binds `0.0.0.0:5173` for WSL↔Windows reachability.
- **Panels:** Drone Status, Spatial Telemetry, Live Temperature, Safety & Hazard Log (Operator View, always expanded), Mission Clock, Agent Diagnostics (Engineering Diagnostics, collapsible `<details>` with a green-top-border footer summary).
- **Palette:** 8 tokens locked in `webapp/src/theme/tokens.ts` and mirrored as CSS custom properties. No other color literals anywhere in the webapp.
- **Agent Diagnostics** is the autonomous Day 8 Nemotron agent's observation panel — NOT a chat widget. Zero text input / send button / conversational affordance. Read-only surfacing of ReAct-loop state. Phase 2 ships static placeholder; Phase 3 wires `setState` via the `agent_diagnostic` event.
- **Day 12+ OVAS migration path:** swap `EventEmitter.emit()` to push through `omni.kit.livestream.messaging`'s `register_event_type_to_send()`; swap `event_service.py` for the OVAS Session Manager Helm chart; swap EventSource → `@nvidia/ov-web-rtc-react`. Application-code changes: zero (wire format matches production OVAS API).

## Dashboard Startup (Day 7)
Three terminals, run in any order after the **Day 6 hardening** (seeded wind RNG, `world.stop()` before `world.reset()`) is on HEAD:
1. **WSL — FastAPI bridge**: `STARLINK_EVENTS_LOG=/mnt/c/starlink_win/results/events.jsonl python3 -m uvicorn palantir_integration.event_service:app --host 0.0.0.0 --port 8100` (requires `python3 -m pip install --user -r palantir_integration/requirements.txt` on first run — fastapi, uvicorn[standard], aiofiles).
2. **WSL — Vite**: `cd webapp && export NVM_DIR="$HOME/.nvm" && . "$NVM_DIR/nvm.sh" && npm run dev` (WSL-native Node v20+ via nvm; do NOT use Windows Node via interop on `/mnt/c/`).
3. **Windows PowerShell — Isaac Sim**: `.\python.bat C:\starlink_win\scripts\starlink_windows.py --num-steps 5000 --seed 42`. Port 8100 is NOT mapped in `docker-compose.yml`; the FastAPI bridge runs on the WSL host, not inside the container. Chrome on Windows reaches `localhost:5173` and `localhost:8100` via WSL localhost forwarding.

## Current State (after Day 7 Phase 2)
- Data center scene: 12 racks (3 rows × 4) with NVIDIA 42U rack USD assets, 2 PDUs (rotated upright), 2 cable trays, 3 AC stand-ins
- Scene saved as scenes/datacenter_v1.usda (Docker) and scenes/datacenter_v1_win.usda (Windows)
- Rack assets scaled 0.01 (cm→m conversion) with correct Row A/B/C rotations for hot/cold aisle layout
- NVIDIA datacenter asset pack selectively copied (244MB) to assets/datacenter/ on WSL2 native FS
- Assets gitignored; Docker volume mount in docker-compose.yml for container access
- AC wind disturbance: 3 zones (6N, 3m radius, linear falloff + Gaussian turbulence)
- Wind applied to drone rigid body via Pegasus vehicle.apply_force() — PID rejects disturbance
- ThermalFieldNode: 12-rack stochastic thermal model, rack_11 (hot rack) trends to 90C+ after ~45s
- AmbientTempNode: sinusoidal exterior temperature, 1.3x cooling boost when >100F
- ThermalMPCOptimizer: analytical cooling actions dispatched during INVESTIGATE phase
- DataCenterMetrics: PUE computation (cooling overhead model) + GPU utilization ramp (40%→100% over 60s)
- OODA loop fully wired: PATROL → INVESTIGATE → RETURN → PATROL (validated headless + visual)
- Patrol waypoints at Y=±1.8 (0.6m clearance past rack edges at Y=±1.2)
- Investigate approach: Row A from +X, Row B from -X, Row C from -X (all within patrol aisles)
- OODABackend accepts wind_manager, log_dir parameters; saves flight logs to configurable path
- Tuned PID gains: Kp=[10,10,22], Kd=[8.5,8.5,15], Ki=[1.5,1.5,5], Kr=[3.5,3.5,3.5], Kw=[0.5,0.5,0.5]
- OmniGraph ROS 2 publishers: /clock, /drone0/odom, /tf (verified Day 2)
- **Day 6 hardening** (commit `1626ad0`): launcher seeds global `np.random` with `--seed 42` (default) and calls `world.stop()` before `world.reset()`. Verified byte-identical `events.jsonl` across two launches. Eliminates wind-turbulence run-to-run drift.
- **Day 7 Phase 1 emit stack** (`5e7ee94`): EventEmitter + 4 hook points in OODABackend + FastAPI SSE bridge on :8100. Wire format matches `omni.kit.livestream.messaging`. 5 new tests (4 unit + 1 integration). Ruling-authorized narrow edits to OODABackend (`_update_phase` trigger site + `_transition_to` reason kwarg + `update()` telemetry delta); PID/SO(3)/rotor-mixing untouched.
- **Day 7 Phase 1 supplement** (`4aab7fd` + `0710d13`): rotation-aware SSE tail. Detects rotation by inode change (ext4) OR size shrink (WSL `/mnt/c/` v9fs, where NTFS reuses inode across rename+recreate). Reopen seeks to beginning so events written in detection window aren't lost. 2 new tests covering both cases.
- **Day 7 Phase 2 dashboard** (`b4c84fa`): React 19 + TypeScript + Vite 8 under `webapp/`. Six panels, single `useReducer`-driven hook, 8-token palette, Agent Diagnostics as static observation placeholder per v2 contract (NOT a chat widget). 22 source files, ~4.2k LOC.
- **Test baseline: 90/90 pass** (82 Day 6 baseline + 4 event_emitter unit + 1 OODA integration + 2 rotation-tolerance + 1 v9fs-inode-reuse).
- Dual-runtime validation: Docker headless (starlink_standalone.py, CI) + Windows GUI (starlink_windows.py, visual + demo).
- Known issue: drone flies through rack meshes (no collision — deferred to Day 6, see Day 5 Discoveries)
- Known issue: Row A visual gap narrower than Row B-C gap (rack mesh origin asymmetry, needs Docker bbox probe)
- Known issue (Day 6/8 hardening list): second INVESTIGATE cycle Z-axis collapse (drone sinks to floor during cross-aisle transit at ~t=70s, emergency RETURN fallback pins it at Z≈0.25 for rest of run). Deterministic under `--seed 42`. Day 6 PID/Z-gain tuning issue, not Phase 2 dashboard.
- Known issue (Day 6/8 hardening list): PhysX "Physics scenes stepping is not the same" warning still fires once at startup despite `world.stop()` hardening — multi-PhysicsScene condition in the referenced datacenter USD. Does not break the run.
- Known issue (Day 6/8 hardening list): pre-reset `[OODABackend] PATROL: waypoint 1 →` log line appears before `World reset` message. Harmless logging artifact from physics stepping during `simulation_app.update()` scene-layer calls.

## Day 5 Discoveries

### Dual-Runtime Pattern (Docker + Windows)
- Docker containers via WSL2 CANNOT render Isaac Sim GUI (Vulkan limitation — architectural, not config)
- Solution: Docker for headless development/testing; Windows Isaac Sim for visual validation
- scripts/starlink_windows.py mirrors starlink_standalone.py with Windows-native paths, no ROS 2
- scripts/sync_to_windows.bat syncs code/config/scenes/assets from WSL2 → C:\starlink_win via robocopy
- Windows Isaac Sim bundles Humble (not Jazzy) — ROS 2 bridge fails but OODA loop runs without it
- YAML files must use encoding="utf-8" on Windows (default cp1252 can't decode rack_layout.yaml)

### Investigate Approach Directions
- Row A (X=0, rotation 180°): investigate offset +1.0 → approach from Aisle 1 (+X side)
- Row B (X=2.07, rotation 0°): investigate offset -1.0 → approach from Aisle 1 (-X side)
- Row C (X=4.14, rotation 180°): investigate offset -1.0 → approach from Aisle 2 (-X side)
- All investigate targets stay within patrol aisles — no collision box crossings required

### FAILED: Rack Collision Attempts (deferred to Day 6)
Three approaches were tried and all failed:
1. **PhysicsCollisionAPI on rack Xform prims**: Rack USD assets have metersPerUnit=0.01. When CollisionAPI is applied to the Xform parent with 0.01 scale, PhysX generates collision mesh from the referenced geometry in its LOCAL cm-space, interpreting cm values as meters. Result: 100x oversized invisible collision volumes that trap the drone at spawn.
2. **Invisible UsdGeom.Cube box proxies**: Created 12 Cube prims at rack_layout.yaml positions with CollisionAPI. Problem: rack USD mesh origin is at one edge (not center), so collision boxes centered on YAML positions don't align with visual rack meshes. PhysX pushes drone to Z=0 on contact. Patrol route crossing Row B requires flying through collision boxes — collision deflects drone downward.
3. **Patrol altitude raise to 2.3m**: Rejected — thermal inspection drone must fly through aisles at rack height, not over racks.
- **Root cause**: rack mesh bounding box offset relative to prim origin is unknown. The build script (build_datacenter_scene.py) probes this with UsdGeom.BBoxCache inside Docker, but we cannot run this probe on Windows. Day 6 must run the bbox probe in Docker, then either reposition collision boxes to match actual visual rack extents, or adjust YAML rack positions to account for the mesh origin offset.
- **Root cause 2**: patrol route crosses Row B during aisle-to-aisle transit. Even with correctly positioned collision boxes, the drone must cross Row B at the rack row ends (Y > rack edge). Patrol waypoints were moved to Y=±1.8 for clearance.

## Day Progress
- Day 0: Project scaffolding
- Day 1: Isaac Sim 5.1 + Pegasus v5.1 + ROS 2 Jazzy environment validated
- Day 2: ROS 2 Jazzy bridge + OmniGraph sensor pipeline verified (drone spawns, odom flows)
- Day 3: OODABackend — drone flies under PID control, patrols waypoints, phase skeleton wired
- Day 4: Data center scene + AC wind disturbance + thermal rack visualization + PUE metrics
- Day 5: Full stochastic thermal model + MPC optimizer + OODA loop validated (dual-runtime)
- Day 6: Visual validation + multi-aisle PhysX (bbox-measured geometry, aisle-aware routing, PhysX collision, fault-tolerant fallback, 82 tests passing)
- Day 7 v2 (2026-04-20): **aborted** after four Kit 107.3 quirks (see `docs/day7-retrospective.md`). Reverted to Day 6 baseline; `thermalsight_ooda/alerts.py` (ThermalAlert dataclass) preserved. Pivoting to NVIDIA GTC 2026 Pandora architecture — React + TypeScript frontend + WebRTC video/data channels — for v3.
- Day 7 v3 (2026-04-22): **Phase 1** (event emitter + FastAPI SSE bridge — `5e7ee94`) → **Day 6 hardening** (seeded wind RNG + `world.stop()` for deterministic replay — `1626ad0`) → **Phase 1 supplement** (rotation-aware tail, inode+size-shrink detection for ext4 and WSL v9fs — `4aab7fd`, `0710d13`) → **Phase 2** (React + TypeScript dashboard, 6 panels consuming live SSE — `b4c84fa`). Operator gate green on Windows with full OODA cycle rendered live in Chrome. Phase 3 (Agent Diagnostics event wiring + UX polish) and Phase 4 (smoke test + demo recording + `docs/day7-pandora-hybrid.md`) pending.

## Key Reference Links
- Isaac Sim 5.1 docs: https://docs.isaacsim.omniverse.nvidia.com/5.1.0/
- Isaac Sim Python API: https://docs.isaacsim.omniverse.nvidia.com/5.1.0/py/index.html
- PhysX (Kit 107): https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/dev_guide/pythonapi.html
- Pegasus: https://pegasussimulator.github.io/PegasusSimulator/
- Cesium quickstart: https://cesium.com/learn/omniverse/omniverse-quickstart/
- NeMo Agent Toolkit: https://docs.nvidia.com/nemo/agent-toolkit/latest/
- Palantir API: https://www.palantir.com/docs/foundry/api-reference
- USD Search: https://build.nvidia.com/nvidia/usdsearch
