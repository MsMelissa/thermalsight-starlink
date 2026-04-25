# Project Starlink — Complete Technical Package (V5.1)

## Multi-Drone Data Center Digital Twin | HelioViews.ai Foundation

**Author:** Mel Torres | CMU 12-831 + HelioViews.ai | April 2026
**Project Path:** `~/project/starlink` (WSL2 native ext4 — NOT /mnt/c/)
**V5.1 Updated:** April 22, 2026 (evening) — Day 7 master-plan entry corrected to reflect the shipped Pandora-hybrid architecture (external React + FastAPI SSE) instead of the abandoned native `omni.ui` architecture. Added full version-history audit trail citing all three design iterations (V1, V2-SUPERSEDED, V3-AUTHORITATIVE). Commit chain from Day 6 baseline through Phase 2 close-out inlined for traceability. No Days 8-12 changes from V5.
**V5 Updated:** April 22, 2026 — Day 7 Phase 2 complete (React dashboard + FastAPI SSE bridge shipped; Pandora-hybrid architecture validated). Days 8-12 rescoped: Nemotron Nano agent moved from implementation to Future Work (paper Section 7); Day 8 pulled forward as Kit App Streaming migration (OVAppStreamer + WebRTC viewport embed, sidestepping Isaac Sim 5.1's removed browser-streaming extension via a separate `usd-viewer` Kit container); Days 9-10 dedicated to ACM sigconf paper production; Day 11 ships the final demo video + submission; Day 12 is buffer/stretch.

### V5.1 Changelog

- **Day 7 master-plan entry corrected:** the V5 Day 7 body block incorrectly described the abandoned native `omni.ui` architecture and referenced `docs/Proposed-Day7-V1.md` (the pre-abandonment plan). Replaced with an accurate description of the shipped Pandora-hybrid architecture, with `docs/day7-dashboard-specs-v3.md` cited as the authoritative spec.
- **Version-history audit trail added:** all three Day 7 design iterations (V1, V2-SUPERSEDED, V3-AUTHORITATIVE) are now listed in the Day 7 block with their relationship to one another explicitly stated. This preserves the decision record that V1 was pre-abandonment, V2 was the failed native `omni.ui` attempt reverted per `docs/day7-retrospective.md`, and V3 is what shipped.
- **Phase 3/4 scope clarified inline:** Phase 3 is the remaining UX polish + Agent Diagnostics panel per `docs/day7-dashboard-specs-v3.md` §6. Phase 4 is minimized to a 45-second demo clip + `docs/architecture.svg` update — the full v3 Phase 4 scope (5-minute OBS walkthrough, `docs/day7-pandora-hybrid.md`) is explicitly dropped per the V5 Day 8 rescope, since the Day 8 migration will produce a better demo artifact on Day 11.
- **Commit chain inlined:** the six commits from Day 6 baseline (`f13b24a`) through Phase 2 close-out (`75c0fc5`) are now listed in the Day 7 block for traceability. Future paper-writing (Days 9-10) can cite specific commits as evidence for specific claims.
- No Days 8-12 changes from V5. No changes to Days 1-6.

### V5 Changelog

- **Day 7 actual shipped architecture (corrects stale V4 Day 7 entry below):** Pandora-hybrid — React + TypeScript + Vite dashboard on :5173 consuming FastAPI SSE on :8100; Isaac Sim writes `{event_type, payload}` events to `results/events.jsonl`; wire format deliberately matches `omni.kit.livestream.messaging` so Day 8 migration is a transport swap, not a schema change. The native `omni.ui` approach described in V4 Day 7 was attempted as v2, hit four distinct Kit 107.3 quirks, and was reverted. The V4 Day 7 entry is **superseded** by this note and by `docs/day7-dashboard-specs-v3.md`.
- **Day 8 redirected from Nemotron agent to Kit App Streaming migration:** Research confirmed the NVIDIA-canonical React pattern (`@nvidia/omniverse-webrtc-streaming-library` v5.17.0 + `OVAppStreamer` + `StreamType.DIRECT`) validated at GTC 2026. Isaac Sim 5.1 cannot serve the browser client directly (extension removed; GitHub Discussion `isaac-sim/IsaacSim#413`), so the Day 8 architecture splits rendering into a separate `nvcr.io/nvidia/omniverse/usd-viewer:109.0.2` Kit container while Isaac Sim retains simulation. This upgrade ships the "production story" demo the Day 7 two-window OBS capture only gestured at.
- **Days 9-10 redirected from agent evaluation to paper production:** Research question refined to foreground the already-empirically-validated fault-tolerance contribution (in-vivo emergency fallback activation during Day 6 Windows GUI run) rather than claiming novelty in thermal anomaly detection. Reframe: "Can a fault-tolerant, aisle-aware autonomous inspection loop maintain thermal anomaly detection under non-deterministic rendering-induced timing variance?"
- **Nemotron agent moves to Future Work (paper Section 7):** CMU 12-831 rubric language is "decision-making algorithms (including AI-based approaches)." The existing system has four such algorithms — MPC optimizer, aisle-aware path planner, rule-based OODA state machine, fault-tolerant re-planner — all satisfying the rubric under the canonical Russell & Norvig definition of AI. LLM/SLM integration is not currently required; the integration path is documented in the paper with the {event_type, payload} wire format already providing the hook point.
- **Day 11 unchanged in intent:** final demo + paper submission. Uses Day 8 architecture if shipped, Day 7 two-window fallback if spilled. The Day 7 demo asset remains as a guaranteed fallback.
- **Day 12 unchanged in role as buffer/stretch**, with stretch deliverables updated to reflect the Day 8 rescope (bi-directional control via WebRTC data channel is now a Day 12 stretch, not a Day 10 deliverable).
- Days 1-7 content unchanged from V4 with the single correction noted above about Day 7's shipped architecture.

### V4 Changelog

- **Day 6 scope change:** Real Palantir Foundry integration removed. Day 6 is now focused exclusively on PhysX collision and asset geometry (rack mesh bbox probe + collision alignment) — the blocker carried over from Day 5.
- **Day 7 scope expansion:** Combined with the mock alert system. Day 7 now delivers the operational dashboard AND the mock Palantir alert pipeline (ontology-shaped ThermalAlert objects rendered in the dashboard alert feed). End-to-end smoke test now runs: thermal anomaly → OODA detect → mock alert created → alert visible in dashboard.
- **Honest framing:** What Day 7 ships is a mock alert system modeled on the Palantir ontology schema (ServerRack, InspectionDrone, ThermalAlert, CoolingAction) — NOT real Foundry integration. CMU presentation and HelioViews pitch language must reflect this distinction.
- **Day 8 unchanged:** Nemotron Nano thermal agent (ReAct loop + 3 tools via NIM API).
- **Day 12 addition:** Real Palantir Foundry Developer Tier integration added to stretch bullets (OAuth 2.0 + REST API + OSDK, replacing the mock path in `PalantirClient` with a dual-path client that tries Foundry first).
- Days 1-5, 8-11 content unchanged from V3.

### Previous Changelogs

**V3 (April 10, 2026):**

- Days 1-5 updated to reflect actual execution results (not plans)
- Day 5 visual validation blocker documented — Docker GUI is dead, Windows Isaac Sim is the only GUI path
- Day 7 replaced: Cesium geospatial → Operational Dashboard (Palantir metrics, OODA state, thermal heatmap)
- Days 8-10 replaced: Fleet scaling + NeMo fleet coordinator → Nemotron Nano thermal anomaly decision agent + evaluation harness
- NeMo Agent model: `nvidia/nemotron-3-nano-30b-a3b` via NIM API (not local — 4090 stays on Isaac Sim)
- Stretch goal: Nemotron Nano vs Llama 3.1 70B accuracy-latency tradeoff evaluation
- Multi-drone fleet scaling moved to documented future work (single-drone OODA loop is the core proof)
- Repository structure updated to reflect new agent and dashboard directories

**V2 (April 5, 2026):**

- Isaac Sim 5.1.0 container is based on **Ubuntu 24.04 Noble** (not 22.04 Jammy)
- ROS 2 **Jazzy** required (Humble has no Noble packages)
- Two Python interpreters: `/isaac-sim/python.sh` (3.11) and `/usr/bin/python3` (3.12)
- Docker Desktop removed — Docker Engine in WSL2 only
- All development on WSL2 native ext4 (not Windows /mnt/c/)
- Dockerfile requires: `USER root`, `pip3`, `--break-system-packages`, `--ignore-installed`
- `.wslconfig` memory allocation documented
- Pegasus installed via `/isaac-sim/python.sh -m pip install -e .`

---

# PART 1: CLAUDE.md

See separate file: `CLAUDE.md`

---

# PART 2: VERSION COMPATIBILITY MATRIX (Verified Day 1 Build)


| Component         | Version                   | Install Method                                                                         | Compatibility                                  |
| ----------------- | ------------------------- | -------------------------------------------------------------------------------------- | ---------------------------------------------- |
| Isaac Sim         | **5.1.0**                 | NGC container `nvcr.io/nvidia/isaac-sim:5.1.0`                                         | Base: Ubuntu 24.04 Noble, Kit 107.3            |
| Isaac Sim Python  | **3.11**                  | Bundled at `/isaac-sim/python.sh`                                                      | Use for ALL isaacsim/pegasus imports           |
| System Python     | **3.12**                  | Ubuntu 24.04 default `/usr/bin/python3`                                                | Use ONLY for ROS 2 Jazzy tools                 |
| Omniverse Kit     | **107.3**                 | Bundled with Isaac Sim                                                                 | Required for extensions                        |
| PhysX             | **5.4**                   | Bundled                                                                                | Rigid bodies, forces, articulations            |
| Pegasus Simulator | **v5.1.0**                | Git submodule + `/isaac-sim/python.sh -m pip install -e extensions/pegasus.simulator/` | Must install into Isaac Sim Python, NOT system |
| ROS 2             | **Jazzy Jalisco**         | `ros-jazzy-`* apt packages inside container                                            | Noble base requires Jazzy (NOT Humble)         |
| NIM API           | **Nemotron Nano 30B-A3B** | `nvidia/nemotron-3-nano-30b-a3b` via build.nvidia.com                                  | Free API key, zero local hosting               |
| NIM API (eval)    | **Llama 3.1 70B**         | `meta/llama-3.1-70b-instruct` via build.nvidia.com                                     | Stretch goal: accuracy-latency comparison      |
| Palantir Foundry  | **Dev Tier**              | Free account at palantir.com/developers                                                | REST API + OSDK                                |
| Docker            | **Docker Engine**         | Installed inside WSL2 (NOT Docker Desktop)                                             | nvidia-container-toolkit for GPU               |
| WSL2 host         | **Ubuntu 22.04**          | Windows WSL2                                                                           | Hosts Docker Engine, git, VS Code              |
| Container base OS | **Ubuntu 24.04 Noble**    | Inside Isaac Sim NGC container                                                         | Drives all package choices                     |
| NVIDIA Driver     | **581.95+**               | Windows system install                                                                 | RTX 4090 support, GPU passthrough              |


### NOT Used (Verified)

- **Omniverse Launcher:** Deprecated Oct 2025
- **Docker Desktop:** Licensing restrictions for commercial use; removed from system
- **ROS 2 Humble:** No Noble apt packages exist — Jazzy is required
- `**pip` command:** Noble uses `pip3` with `--break-system-packages`
- `**python` command:** Noble has `python3` only (no unversioned `python`)
- **Isaac Sim 6.0:** Early Dev Release only — not production ready
- **MEGA Blueprint:** Not yet available ("Notify When Available")
- **OmniDrones:** Stuck on Isaac Sim 4.1 — not compatible
- **Cesium for Omniverse:** Removed from scope — requires Windows-native Isaac Sim GUI, adds complexity without core value
- **Local LLM hosting:** 4090 VRAM dedicated to Isaac Sim — all LLM inference via NIM API

### Two-Python Architecture (CRITICAL)


| Python           | Path                   | Version | Use For                                     |
| ---------------- | ---------------------- | ------- | ------------------------------------------- |
| Isaac Sim Python | `/isaac-sim/python.sh` | 3.11    | Isaac Sim, Pegasus, simulation, OODABackend |
| System Python    | `/usr/bin/python3`     | 3.12    | ROS 2 Jazzy CLI tools, system scripts       |


**ROS 2 and Isaac Sim CANNOT share the same Python process.** They communicate over ROS topics at runtime. This is by design — Isaac Sim includes `/isaac-sim/setup_ros_env.sh` for bridge configuration.

### Dual-Runtime Architecture (Discovered Day 5)


| Runtime                  | Purpose                                            | Where                                                                |
| ------------------------ | -------------------------------------------------- | -------------------------------------------------------------------- |
| Docker on WSL2           | Headless development, testing, CI, ROS 2 topics    | `docker compose run starlink`                                        |
| Windows-native Isaac Sim | GUI visual validation, portfolio screenshots/video | `C:\isaacsim\python.bat C:\starlink_win\scripts\starlink_windows.py` |


Docker containers cannot forward Vulkan/GUI through WSLg. Isaac Sim's WebRTC streaming plugin fails with `0x800E8401`. Native WSL2 Isaac Sim fails GPU detection. **Windows-native Isaac Sim is the only GUI path.** This is consistent with NVIDIA's own recommendation: container for headless deployment, workstation install for GUI.

---

# PART 3: SPRINT PLAN (12 Days × 6 Hours)

## Phase 1: Foundation (Days 1-4) — Single Drone

### Day 1: Environment Setup (6h) ✅ COMPLETE

**Objective:** Isaac Sim 5.1.0 running in Docker, Pegasus installed, scene loads.

- Isaac Sim NGC container confirmed Ubuntu 24.04 Noble (not 22.04)
- ROS 2 Jazzy required (Humble has no Noble packages)
- Dockerfile fixed: `USER root`, `pip3`, `--break-system-packages`, `--ignore-installed`
- Pegasus v5.1.0 installed via `/isaac-sim/python.sh -m pip install -e extensions/pegasus.simulator/`
- Docker Desktop removed, Docker Engine installed in WSL2
- Repo migrated from `/mnt/c/` to WSL2 native `~/project/starlink` (3-10x I/O improvement)

**Commit:** `"Day 1: Environment — Isaac Sim 5.1 + Pegasus v5.1 + ROS 2 Jazzy validated"`

### Day 2: ROS 2 Bridge + Sensor Pipeline (6h) ✅ COMPLETE

**Objective:** Drone spawn bug fixed. Sensor data flows from Isaac Sim to ROS 2. Topics verified.

- Drone spawn bug fixed: USD stage not initialized before `Multirotor()` — added `simulation_app.update()` + `world.reset()` before spawn
- `isaacsim.ros2.bridge` extension enabled programmatically in standalone script
- OmniGraph sensor publishers built: `/clock`, `/drone0/odom`, `/tf` (camera/LiDAR deferred)
- ROS 2 Jazzy topic verification via `ros2 topic list` + `ros2 topic echo`
- Jazzy/Humble bridge compatibility confirmed (Isaac Sim internal ROS libs work with Jazzy CLI)

**Commit:** `"Day 2: ROS 2 Jazzy bridge + sensor pipeline verified"`

### Day 3: OODA Controller + PID (6h) ✅ COMPLETE

**Objective:** OODABackend makes drone fly waypoints under PID control.

- OODABackend refactored to inherit from Pegasus `Backend` ABC
- Full PID + SO(3) attitude inner loop ported from Pegasus NonlinearController reference
- Rotor mixing via `vehicle.force_and_torques_to_velocities(u_1, tau)`
- PATROL waypoint cycling with distance threshold (0.3m)
- Phase state machine skeleton: PATROL → INVESTIGATE → RETURN (stub transitions)
- Unit tests: `test_decide.py`, `test_orient.py` — pure math, no Isaac Sim dependency

**Commit:** `"Day 3: OODABackend — drone flies under PID control"`

### Day 4: Scene Construction + AC Wind + Server Racks (6h) ✅ COMPLETE

**Objective:** Realistic data center scene with wind disturbance and visual thermal feedback.

- 12 server racks placed from NVIDIA Data Center Assets Pack (33 USD models, local)
- 3 aisles × 4 racks, hot/cold aisle config, USD references with instancing
- AC wind disturbance wired into OODABackend; PID rejects disturbance
- Rack visualizer with emissive color ramp (blue→green→yellow→red)
- PUE and data center metrics logging
- Stub thermal model (sinusoidal test signal) for visual validation

**Commit:** `"Day 4: Data center scene — NVIDIA racks + AC wind + thermal visualization + PUE metrics"`

## Phase 2: Intelligence Stack (Days 5-7)

### Day 5: Thermal Field + MPC Optimizer (6h) ✅ COMPLETE

**Objective:** Spatial thermal model drives anomaly detection. Drone autonomously investigates hot racks.

- `thermal_field_node.py`: 12 independent stochastic thermal models replacing Day 4 sinusoidal stub
- Rack_C3 designated "hot rack" — trends toward 90°C after ~30s sim time
- 85°C anomaly threshold triggers PATROL → INVESTIGATE → RETURN → PATROL
- `ambient_temp_node.py`: exterior temperature sensor, >100°F triggers 1.3× cooling boost
- MPC optimizer: cost function defined, scipy.optimize.minimize
- 49 unit tests passing (headless Docker)
- Dual-runtime pattern discovered: Docker for headless CI, Windows-native Isaac Sim for GUI validation

**Commit:** `"Day 5: Thermal field + MPC optimizer — spatial anomaly detection"`

### Day 6: Visual Validation + Multi-Aisle PhysX (6h) ✅ COMPLETE

**Objective:** Fix rack geometry via measured bbox probe, implement PhysX collision, build aisle-aware motion planning, validate dual-runtime.

- Geometry correction via `scripts/probe_rack_bbox.py` using `UsdGeom.BBoxCache.ComputeAlignedRange()` — measured rack dimensions 1.4216 x 0.6035 x 3.1663m, origin-to-center offset +/-0.7211m in X. Equal 1.0m aisles (Row A at X=0, Row B at 2.4216, Row C at 4.8432).
- 12 PhysX collision boxes authored at visual rack centers (not prim origins), full rack height (3.17m), with `UsdPhysics.CollisionAPI` + `PhysxSchema.PhysxCollisionAPI` (contactOffset=0.02, restOffset=0.01).
- Drone sphere collider (r=0.2m) on `/World/drone0/body/drone_collider` — Iris USD lacks CollisionAPI natively.
- `WaypointRouter` (`thermalsight_ooda/waypoint_router.py`) with aisle-aware routing via transit nodes at Y=+/-1.8, exit-node-always-enqueued rule, segment-AABB clearance checks, transit-zone safety assertions.
- Fault-tolerant emergency return fallback — validated in vivo during Windows GUI run: drone recovered from transit-zone assertion to patrol altitude and resumed normal operations. Constitutes validated fault-tolerance under non-deterministic timing conditions.
- Dual-runtime validation: Docker 10,000-step run passed all gate criteria cleanly (Z in [1.18, 2.0], zero fallbacks, 20+ complete OODA cycles). Windows GUI confirmed equal aisle spacing, collision behavior, thermal emissive colors, cross-aisle 3-waypoint routing.
- 77 tests passing (49 pre-Day 6 + 25 new waypoint router tests + 3 new integration tests).
- Original Day 6 Objective B (Palantir integration via FastAPI + httpx) redirected to Day 7 as a planned native `omni.ui` dashboard; that `omni.ui` approach was attempted as Day 7 v2 and reverted. Day 7 v3 (what shipped) uses an external React + FastAPI SSE dashboard instead. See the Day 7 block below for the full version history.

**Commit:** `"Day 6: Visual validation + multi-aisle PhysX — bbox-measured geometry, aisle-aware routing, PhysX collision, fault-tolerant fallback validated dual-runtime"`

### Day 7: Operational Dashboard — Pandora-Hybrid Architecture (6h Phase 1-2 complete; Phase 3-4 in progress)

**Objective:** Operator-facing React dashboard consuming a structured event stream from Isaac Sim via a FastAPI SSE bridge. Wire format (`{event_type, payload}`) matches NVIDIA's `omni.kit.livestream.messaging` schema so the Day 8 Kit App Streaming migration is a transport swap with zero application-code changes.

- **Architecture (what shipped):** Isaac Sim 5.1 writes structured events to `results/events.jsonl` via `thermalsight_ooda/event_emitter.py`. FastAPI service `palantir_integration/event_service.py` tails the log on port 8100 and serves Server-Sent Events. React + TypeScript + Vite dashboard on port 5173 subscribes via `EventSource` and renders six panels (four Operator View, two Engineering Diagnostics).
- **Six panels:** Drone Status (plain-English phase labels — "Routine Scan" / "Checking Hotspot" / "Returning to Base"), Spatial Telemetry (live aisle label from `WaypointRouter.current_aisle()` geometry), Live Temperature (rack_11 with 85°C red threshold), Safety & Hazard Log (scrolling ThermalAlert cards), Mission Clock (Engineering Diagnostics, collapsed by default), Agent Diagnostics (Day 8 scaffold — five components, four methods; only `setState` wired in Day 7 via `agent_diagnostic` event).
- **Wire format discipline:** `{event_type, payload}` adopted from `C:\isaacsim\extscache\omni.kit.livestream.messaging-1.1.1\...\test_livestream_messaging.py` verbatim. Four event types: `thermal_alert`, `phase_change`, `telemetry`, `agent_diagnostic`. The format match is what makes Day 8's Kit-WebRTC migration a transport-only swap.
- **Phase 1 complete (commit `5e7ee94`):** EventEmitter + 4 unit tests + 1 integration test + DecideModule/OODABackend wiring + FastAPI SSE bridge + operator-gate verified end-to-end on Windows Isaac Sim + WSL2 FastAPI.
- **Phase 1 supplements (commits `4aab7fd`, `0710d13`):** rotation-aware file tail (reopen on rename; detect size-shrink for WSL v9fs inode reuse). Operator-hardening fixes discovered during live smoke test.
- **Phase 2 complete (commit `b4c84fa`):** React dashboard scaffolded, five panels consuming live SSE, operator-gate verified.
- **Day 6 hardening (commit `1626ad0`, incidental):** seed wind RNG + `world.stop()` before reset for deterministic launcher replay.
- **Post-commit doc sync (commit `75c0fc5`):** CLAUDE.md + README.md updated to reflect shipped state.
- **Phase 3 in progress (this sprint):** `AgentDiagnostics.tsx`, color-palette rigor, plain-English label audit, Engineering Diagnostics collapsed-by-default, responsive layout. Scope is `webapp/` only.
- **Phase 4 minimized (per V5.1 rescope):** 45-second demo clip for presentation + `docs/architecture.svg` update. The original v3 Phase 4 scope (full 5-minute OBS walkthrough, `docs/day7-pandora-hybrid.md`) is dropped from the critical path — the Day 8 migration produces a better demo artifact on Day 11, and the architecture story is documented in this master plan + the updated §8 of `docs/day7-dashboard-specs-v3.md`.

**Version history (audit trail — three design iterations converged on the shipped architecture):**

- `docs/Proposed-Day7-V1.md` — Original Day 7 plan (pre-abandonment). Combined dashboard + mock Palantir alert system in a single scope. SUPERSEDED.
- `docs/day7-dashboard-specs-v2-SUPERSEDED.md` — Native `omni.ui` extension attempt (`thermalsight_dashboard` loaded inside Isaac Sim). Hit four distinct Kit 107.3 quirks across 8 hours of debugging per `docs/day7-retrospective.md`. SUPERSEDED, reverted cleanly to Day 6 baseline.
- **`docs/day7-dashboard-specs-v3.md` — AUTHORITATIVE.** Pandora-hybrid architecture inspired by NVIDIA's GTC 2026 reference pattern. External React dashboard + FastAPI SSE bridge + wire format frozen for Day 8 migration. **This is the spec that shipped.** Day 7 Phase 1 and Phase 2 commits trace directly to §5-6 of this doc.

**Commit chain (Day 6 baseline → Day 7 current):**
```
75c0fc5  docs: Day 7 post-commit sync — CLAUDE.md + README.md
b4c84fa  Day 7 Phase 2: React dashboard — 5 panels consuming live SSE stream
0710d13  Day 7 Phase 1 supplement fix: detect events.jsonl rotation by size shrink
4aab7fd  Day 7 Phase 1 supplement: reopen SSE tail on events.jsonl rotation
1626ad0  Day 6 hardening: seed wind RNG + world.stop() before reset
5e7ee94  Day 7 Phase 1: event emitter + FastAPI SSE bridge — Pandora wire format
f13b24a  [Day 6 baseline — pre-Day 7]
```

**Commit (Phase 3 pending):** `"Day 7 Phase 3: Agent diagnostics scaffold + operator UX polish (color palette, plain-English labels)"`
**Commit (Phase 4 pending, minimized):** `"Day 7 Phase 4: 45-second demo capture + architecture.svg — Day 7 close"`

## Phase 3: Kit App Streaming Migration + Paper Production (Days 8-10) **Thu 4/23 - Sat 4/25**

### Day 8: Kit App Streaming Migration — React-Embedded Viewport (8-14h, spill-tolerant) **Thu/Fri**

**Objective:** Replace the two-window OBS demo pattern with a single-pane React dashboard that embeds the Omniverse Kit viewport via WebRTC, using the NVIDIA-canonical `OVAppStreamer` + `StreamType.DIRECT` architecture validated at GTC 2026.

- Rationale: Day 7's `{event_type, payload}` SSE wire format was intentionally chosen to match the `omni.kit.livestream.messaging` schema. Day 8 cashes in that design decision — the transport swaps from SSE to WebRTC data channel with zero application-code changes to the event layer. The upgrade is a deliberate Day 12-class deliverable pulled forward because of research confirming the path is NVIDIA-canonical and the wire format already matches.
- Architecture: Isaac Sim 5.1 continues to simulate the drone + PhysX + thermal field + emit `events.jsonl` (unchanged from Day 7). A second process running the `nvcr.io/nvidia/omniverse/usd-viewer:109.0.2` Kit container loads the data-center USD scene and renders. A drone-transform bridge publishes `/World/drone0` pose updates from Isaac Sim to the Kit container (file-based or localhost socket — simplest-that-works). React dashboard embeds the Kit viewport via `@nvidia/omniverse-webrtc-streaming-library` v5.17.0 from NVIDIA's Artifactory.
- Known blocker on Isaac Sim 5.1 direct browser streaming: `omni.services.livestream.webrtc` extension was removed in 5.1 (confirmed GitHub Discussion `isaac-sim/IsaacSim#413`). The Kit container path sidesteps this blocker by using a separate Kit app as the rendering service while Isaac Sim remains the simulation service.
- Phase 1 (2h): Stand up the Kit `usd-viewer` container with `--network=host` (requires Docker Engine native in WSL2, not Docker Desktop — verify before starting). Load a static scene USD export. Confirm WebRTC negotiation on localhost:49100 signaling + UDP 47998 media.
- Phase 2 (3h): Scaffold `webapp/src/hooks/useLocalKit.ts` per the NVIDIA GTC 2026 "Develop AI-Powered Operational Dashboards for Digital Twin Applications" lab pattern (instructors Ashley Goldstein + Justine Lin, March 2026). Wire `OVAppStreamer` + `DirectConfig` + `useMemo` wrapping to prevent WebRTC reconnect on every render.
- Phase 3 (3h): Drone-transform publisher — serialize `self._position` + `self._orientation` from `OODABackend.update()` to a JSONL file or TCP socket the Kit container subscribes to. Kit-side Python extension reads the stream and drives `/World/drone0` transform. Target: ≤100ms sim-to-viewport lag.
- Phase 4 (2h): Integration — fold `OVAppStreamer` into existing `App.tsx` grid layout. Add `streamingEvents.ts` module for outbound React → Kit data-channel messages (monitoring toggle, utilization slider stubs for future Day 12 bi-directional control). Retain existing SSE event stream for all non-viewport panels (telemetry, hazard log, agent diagnostics).
- Spill-tolerance: if the container won't negotiate WebRTC by hour 6, fall back to Track 3 from research ("JPEG-over-SSE viewport") — 10-15 fps in-browser MJPEG from `omni.kit.viewport.utility.capture_viewport_to_file`, served through the existing FastAPI SSE bridge as `data:image/jpeg;base64,...` frames. This path is deterministic and ships by hour 8. The Day 7 two-window OBS demo capture remains in `results/day7-demo.mp4` as the guaranteed fallback asset for the demo video.
- Research reference: `docs/day8-streaming-decision-matrix.md` (migrated from chat research artifact).

**Commit:** `"Day 8: Kit App Streaming migration — OVAppStreamer + WebRTC viewport embed (or JPEG-SSE fallback); SSE events preserved"`

### Day 9: Paper Production — Introduction, Related Work, System Architecture (6h) **Fri/Sat**

**Objective:** Draft Sections 1-4 of the ACM sigconf paper using the `acm-sigconf-paper-skill` Claude skill. Frame the research question around fault-tolerance under non-deterministic timing variance — a contribution already empirically validated by the Day 6 in-vivo emergency-fallback activation during the Windows GUI run.

- Paper skill invocation: `https://github.com/MsMelissa/acm-sigconf-paper-skill`. Skill auto-generates the LaTeX scaffold from `paper_config.yaml`; Day 9-10 work is content, not LaTeX plumbing.
- Research question, refined: **"Can a fault-tolerant, aisle-aware autonomous inspection loop maintain thermal anomaly detection under non-deterministic rendering-induced timing variance?"** This reframe is stronger than the original "can we detect" because it foregrounds a contribution the existing system already demonstrates (the Day 6 Windows GUI fallback activation is in-vivo evidence) rather than claiming novelty in thermal anomaly detection itself.
- Section 1 — Introduction (1h): Data center thermal management as an active-sensing problem. Drone-based inspection as a complement to static IoT sensors. The timing-variance concern for digital twins operating under GPU-contended rendering loads. Contribution statement: measurement-driven geometry, aisle-aware routing with safety-constrained re-plan, empirical fallback validation.
- Section 2 — Related Work (1h): Static thermal monitoring (ASHRAE, Uptime Institute guidance), digital twin platforms (Omniverse, Mevea, AnyLogic), OODA loop in autonomous systems (Boyd 1996; recent robotics applications), PhysX in simulated robotics, Pegasus/MAVROS for drone simulation. No LLM-agent related work needed (per Section 7 reframe).
- Section 3 — System Architecture (2h): Isaac Sim 5.1 + PhysX 5.4 + Pegasus v5.1.0. ROS 2 Jazzy bridge. Dual-runtime pattern (Docker headless CI + Windows GUI validation). Two-Python architecture rationale. Kit App Streaming as Day 8 rendering service. Architecture diagram (update `docs/architecture.svg` to show the Day 8 Kit-container split).
- Section 4 — Decision Algorithms (2h): Four layers, all "AI-based approaches" per CMU 12-831 rubric language:
  1. **Classical AI — MPC optimizer:** `scipy.optimize.minimize` over thermal state cost function. Decision-making under an explicit model of future thermal evolution.
  2. **Classical AI — Aisle-aware path planning:** `WaypointRouter` with segment-AABB clearance checks, exit-node enforcement, transit-zone safety assertions. Graph-based planning with geometric constraints.
  3. **Rule-based agent architecture — OODA loop:** Observe-Orient-Decide-Act cycle with thermal-threshold state transitions (PATROL → INVESTIGATE → RETURN). Explicit perceive-reason-act decomposition, the canonical rule-based agent pattern.
  4. **Fault-tolerant re-planning:** Emergency fallback activated on transit-zone-at-unsafe-Y assertion, Euclidean-nearest safe-node selection with segment-AABB safety check. Constraint-satisfaction fallback planner.
- Architecture SVG update (`docs/architecture.svg`): Day 8 adds the Kit rendering service as a second process. Diagram should show Isaac Sim → events.jsonl → FastAPI SSE → React AND Isaac Sim → drone-transform bridge → Kit container → WebRTC → React (same dashboard, two data streams). Keep the Day 7 SSE-only diagram as `docs/architecture-day7.svg` for historical reference.

**Commit:** `"Day 9: paper sections 1-4 + architecture.svg (Day 8 dual-stream update)"`

### Day 10: Paper Production — Evaluation, Discussion, Future Work (6h) **Sat**

**Objective:** Draft Sections 5-7 with the evaluation grounded in existing empirical artifacts (Day 6 dual-runtime validation, events.jsonl traces, test suite), and the LLM/SLM discussion properly scoped to Future Work.

- Section 5 — Evaluation (2h): Grounded in what actually exists on disk.
  - **Docker headless primary:** 10,000-step run, Z ∈ [1.18, 2.0] throughout, zero fallback activations, all gate criteria passed.
  - **Windows GUI secondary:** full OODA cycle, 12 collision boxes validated, cross-aisle 3-waypoint routing observed, emergency fallback activated once on third INVESTIGATE cycle and recovered successfully. **This is the in-vivo empirical contribution** — a fault-tolerant re-plan triggered under non-deterministic GPU-contended timing variance, and the system recovered autonomously.
  - **Test suite:** 87+ tests passing (82 Day 6 baseline + Day 7 event-emitter unit tests + integration tests + Day 8 viewport-bridge tests).
  - **Decision-algorithm validation:** fallback activation rate (zero in headless, one in GUI across 5000 steps), cross-aisle routing success (100% exit-node reach), MPC cost-function convergence.
  - No comparison-to-baseline needed for core claims. The contribution is "system exists and demonstrates the named property under realistic rendering load."
- Section 6 — Discussion: Pros & Cons (1.5h): **This section directly satisfies the 15% rubric criterion "Depth of discussion related to pros/cons."** Address honestly:
  - **Pros:** Measurement-driven geometry eliminates guess-and-check debugging. Dual-runtime (Docker headless CI + Windows GUI visual) separates reproducibility from fidelity. Aisle-aware routing plus exit-node enforcement produces deterministic paths under normal conditions. Fault-tolerant fallback provides recoverable behavior under timing variance — validated in vivo. Kit App Streaming integration (Day 8) produces a production-grade operator interface at near-zero incremental development cost because the wire format was pre-committed in Day 7.
  - **Cons / limitations:** Single-drone only (multi-drone is future work). MDL shader resolution warnings on Windows cosmetic-only but unaddressed. Cross-aisle transit at 2.4m segment length can induce transient Z excursion under GUI timing — fallback recovers, but root cause (PID tilt-coupling) is not fixed. Thermal field is stochastic simulation, not real sensor data — "real measurements" requirement met via ROS 2 topic schema compatibility, not actual hardware. Isaac Sim 5.1 browser-streaming extension removal forced a split-process rendering architecture.
  - **Design tradeoffs:** Rule-based OODA state machine vs. learned policy — rule-based chosen for interpretability and auditability under safety constraints. MPC over scipy.minimize vs. reinforcement-learning controller — scipy chosen for deterministic reproducibility. `{event_type, payload}` wire format adopted pre-emptively vs. ad-hoc JSON — pre-commitment paid off at Day 8 migration.
- Section 7 — Future Work + LLM/SLM Analysis (2h): **The write-up below.** Argues that an LLM/SLM is not currently needed, and describes the path to integrate one when it becomes justified.
- Section 8 — Conclusion (0.5h): Research question answered, contributions summarized, validation evidence referenced.

**Commit:** `"Day 10: paper sections 5-7 + future-work LLM analysis + conclusion"`

## Phase 4: Demo + Submission (Days 11-12) **Sun 4/26 - Mon 4/27**

### Day 11: Final Demo Video + Paper Polish + Submission (6h) **Sun**

**Objective:** Record the updated demo using the Day 8 Kit-streaming architecture (if shipped) or the Day 7 two-window fallback (if spilled), finalize paper formatting, submit.

- Demo video (2h): Capture the Day 8 single-pane dashboard with embedded Kit viewport — the "production story." 3-5 min narrated walkthrough. If Day 8 spilled and only JPEG-SSE fallback shipped, record against that — honest framing: "the viewport is MJPEG-over-SSE for the demo; Kit App Streaming is the next-phase upgrade." Save to `results/day11-demo.mp4`. The existing `results/day7-demo.mp4` remains as a secondary artifact.
- Paper polish (3h): Read through sections 1-8 for grammar, clarity, citation consistency (rubric line items: formatting 15%, grammar/clarity 15%). Verify ACM sigconf LaTeX builds cleanly via the `acm-sigconf-paper-skill`. Fix any \cite broken references. Run a spell-check pass. Read the abstract last and rewrite it after the body is stable.
- Submission prep (45m): Final PDF export. Check page limit compliance. Verify all figures referenced in text actually exist in `figures/`. Zip source + PDF.
- README + master doc updates (15m): README gets a "Day 11 — Submission" top-level section with a 1-paragraph project summary, demo video link, paper PDF link, and GitHub repo badges. `PROJECT_STARLINK_COMPLETE_V5.md` Day 11 entry updated to reflect actual outcomes.

**Commit:** `"Day 11: final demo video + paper submission — Project Starlink complete"`

### Day 12: Buffer / Stretch (6h) **Mon**

**Objective:** Reserved for any slippage from Days 8-11. If unused, convert to stretch deliverables that strengthen the HelioViews.ai pitch but are not required for the CMU paper.

- **Slippage absorption (priority 1):** If Day 8 spilled into Day 9, if the paper needs another polish pass, or if the demo video needs a retake — this is where it lands. Do not commit to stretch work until Days 8-11 are verified green.
- **Stretch (only if Days 8-11 fully complete):**
  - Bi-directional control: wire a monitoring toggle in the React dashboard that sends a message over the Kit WebRTC data channel to enable/disable the thermal visualization overlay. This is the direct port of the NVIDIA GTC 2026 lab pattern; `OVAppStreamer` + `StreamType.DIRECT` already supports it.
  - Multi-drone spawn (2-3 drones, namespaced): demonstrate the architecture scales. Single-drone remains the validated core; multi-drone is a demonstration of extensibility, not a new evaluation claim.
  - Real Palantir Foundry integration: Dev Tier signup, OAuth 2.0 + REST API + OSDK wiring. This was the original V4 Day 12 stretch; remains valuable for HelioViews.ai but is not on the CMU paper critical path.
  - Nemotron Nano thermal agent scaffold: the `thermalsight_agent/` directory skeleton (per V4 repository structure) with tool definitions + ReAct prompt templates in place, but unused. Demonstrates the integration point is ready without claiming an evaluation.

**Commit (if stretch work shipped):** `"Day 12: stretch — <specific deliverable(s) shipped>"`
**Commit (if buffer absorbed slippage):** `"Day 12: buffer absorbed Day 8/9/10 spill; final state clean"`
---

# PART 4: REPOSITORY STRUCTURE

```
~/project/starlink/                    (WSL2 native ext4 — NOT /mnt/c/)
├── CLAUDE.md                          # Claude Code governing document
├── README.md                          # Portfolio-quality project overview
├── Dockerfile                         # Based on nvcr.io/nvidia/isaac-sim:5.1.0
│                                      # Noble base: USER root, pip3,
│                                      # --break-system-packages, Jazzy not Humble
├── docker-compose.yml                 # GPU runtime, volume mounts
├── requirements.txt                   # Python dependencies (pip3 compatible)
├── .gitignore
│
├── deps/
│   └── pegasus/                       # Git submodule: PegasusSimulator v5.1.0
│                                      # Install: /isaac-sim/python.sh -m pip install -e extensions/pegasus.simulator/
│
├── thermalsight_ooda/
│   ├── __init__.py
│   ├── ooda_backend.py                # Pegasus Backend: OODA loop + PID + SO(3) attitude
│   ├── observe.py                     # ObserveModule — sensor aggregation
│   ├── orient.py                      # OrientModule — filter + thermal alert check
│   ├── decide.py                      # DecideModule — PID wrapper + phase transitions
│   ├── act.py                         # ActModule — rotor mixing + alert dispatch
│   ├── mpc_optimizer.py               # ThermalMPCOptimizer (scipy.optimize.minimize)
│   ├── thermal_field_node.py          # 12-rack stochastic thermal simulator
│   ├── ambient_temp_node.py           # Exterior temperature sensor
│   ├── rack_visualizer.py             # Temperature → emissive material color ramp
│   ├── wind_disturbance.py            # AC unit force field model
│   ├── datacenter_metrics.py          # PUE, utilization, thermal summary
│   └── waypoint_router.py            # Day 6: Aisle-aware motion planning (WaypointRouter)
│
├── thermalsight_agent/
│   ├── agent_node.py                  # ReAct agent loop — polls thermal field, invokes NIM
│   ├── tools.py                       # 3 registered tools: thermal readings, classify, ASHRAE
│   ├── prompts.py                     # ReAct prompt templates for Nemotron Nano
│   └── nim_client.py                  # NIM API client (Nemotron Nano + Llama 70B)
│
├── palantir_integration/               # Day 12 stretch — real Foundry integration
│   ├── client.py                      # (Planned) Dual-path: real Foundry REST API + mock
│   ├── ontology_schema.json
│   ├── mock_server.py                 # (Planned) FastAPI fallback on localhost:8000
│   └── alerts.json
│
├── webapp/                            # Day 7 Pandora-hybrid React dashboard (Vite + TypeScript)
│   ├── package.json                   # Day 7 Phase 2 — npm deps (React 18, EventSource native)
│   ├── vite.config.ts                 # Dev server port 5173
│   └── src/
│       ├── App.tsx                    # Grid layout, 6 panels
│       ├── hooks/
│       │   └── useEventStream.ts      # EventSource wrapper, dispatches by event_type
│       ├── panels/
│       │   ├── DroneStatus.tsx        # Plain-English phase labels
│       │   ├── SpatialTelemetry.tsx   # Live aisle classification
│       │   ├── LiveTemperature.tsx    # rack_11 with 85°C red threshold
│       │   ├── SafetyHazardLog.tsx    # Scrolling ThermalAlert cards
│       │   ├── MissionClock.tsx       # Engineering Diagnostics
│       │   └── AgentDiagnostics.tsx   # Day 7 Phase 3; Day 8 wire point
│       ├── theme/
│       │   └── tokens.ts              # 8-color palette (spec §3)
│       └── types/
│           └── events.ts              # TypeScript for {event_type, payload}
│
├── scenes/                            # USD files created during sprint
├── assets/
│   ├── datacenter/                    # NVIDIA Data Center Assets Pack (33 USD models)
│   └── materials/                     # MDL Material Asset Pack (161 materials)
│
├── scripts/
│   ├── starlink_standalone.py         # Docker launcher: /isaac-sim/python.sh scripts/starlink_standalone.py
│   ├── starlink_windows.py            # Windows GUI launcher: C:\isaacsim\python.bat
│   ├── validate_environment.py        # Day 1 validation script
│   ├── validate_hover.py              # Day 3 PID pass/fail validation
│   ├── build_datacenter_scene.py      # Day 4 scene assembly (Day 6: bbox offset applied)
│   ├── probe_rack_bbox.py            # Day 6 diagnostic: rack mesh bbox measurement
│   ├── run_agent_eval.py              # Day 10 Nemotron vs Llama evaluation harness
│   ├── start_palantir_mock.sh
│   └── demo.sh
│
├── launch/
│   └── starlink_launch.py             # ROS 2 Jazzy launch file
│
├── tests/                             # Run: /isaac-sim/python.sh -m pytest tests/ (77 passing)
│   ├── test_decide.py                 # PID math + phase transitions
│   ├── test_orient.py                 # Orient filter
│   ├── test_ooda_integration.py       # Full OODA cycle + cross-aisle routing
│   ├── test_waypoint_router.py        # Day 6: 25 router unit tests
│   ├── test_wind_disturbance.py       # AC wind zones
│   └── ...
│
├── config/
│   ├── topics.yaml                    # Verified ROS 2 topic names
│   ├── rack_layout.yaml               # Rack positions + AC zone configs
│   ├── thermal_scenarios.yaml         # 8 scripted scenarios for agent eval
│   └── fleet_config.yaml              # Drone config (expandable to multi-drone)
│
├── results/
│   ├── agent_eval_results.json        # Raw evaluation data
│   └── agent_eval_summary.md          # Nemotron vs Llama comparison
│
├── docs/
│   ├── architecture.md
│   ├── setup-guide.md
│   ├── nvidia-tools-inventory.md
│   └── prompt-log/
│
├── .claude/
│   └── skills/
└── package.xml                        # ROS 2 Jazzy package metadata
```

---

# PART 5: NVIDIA DEVELOPER TOOLS INVENTORY


| Tool                    | Where              | Purpose                                    |
| ----------------------- | ------------------ | ------------------------------------------ |
| Isaac Sim 5.1.0         | Core simulation    | Physics, rendering, sensors                |
| PhysX 5.4               | Bundled            | Rigid body forces, collisions, wind model  |
| Pegasus v5.1.0          | Flight dynamics    | Thrust model, rotor mixing, drag           |
| NIM API (Nemotron Nano) | Thermal agent      | LLM-driven anomaly reasoning via ReAct     |
| NIM API (Llama 3.1 70B) | Evaluation         | Accuracy-latency baseline comparison       |
| NGC Containers          | Docker base        | GPU-optimized Isaac Sim container          |
| ROS 2 Bridge            | Communication      | Isaac Sim ↔ ROS 2 Jazzy topics             |
| Data Center Assets Pack | Scene construction | 33 USD server rack/PDU/cable tray models   |
| MDL Material Asset Pack | Visual fidelity    | 161 materials (metals, emissive, concrete) |


---

# PART 6: KEY TECHNICAL DECISIONS

## Dual-Python Container Pattern (Day 1 Discovery)

The Isaac Sim 5.1.0 NGC container ships with two isolated Python environments. This is intentional — Isaac Sim pins specific package versions that conflict with ROS 2 Jazzy's dependencies.

**Rule: Never mix them.**

```bash
# Simulation code (Isaac Sim, Pegasus, OODABackend):
/isaac-sim/python.sh scripts/starlink_standalone.py
/isaac-sim/python.sh -m pytest tests/
/isaac-sim/python.sh -c "from isaacsim import SimulationApp; print('OK')"

# ROS 2 CLI tools (topic inspection, bag recording):
source /opt/ros/jazzy/setup.bash
ros2 topic list
ros2 topic echo /drone0/odom --once

# Installing packages:
# Into Isaac Sim Python:
/isaac-sim/python.sh -m pip install numpy scipy
# Into system Python (for ROS 2 tooling):
pip3 install --break-system-packages --ignore-installed <package>
```

## Docker Build Gotchas (Day 1 Discovery)

These must be in the Dockerfile for the Noble-based Isaac Sim container:

```dockerfile
FROM nvcr.io/nvidia/isaac-sim:5.1.0

# REQUIRED: Isaac Sim container runs as non-root by default
USER root

# REQUIRED: Noble needs explicit pip3 install
RUN apt-get update && apt-get install -y python3-pip

# REQUIRED: Jazzy, not Humble (Noble has no Humble packages)
RUN apt-get install -y ros-jazzy-ros-base ros-jazzy-sensor-msgs ...
ENV ROS_DISTRO=jazzy

# REQUIRED: PEP 668 on Noble — must break system packages
RUN pip3 install --break-system-packages --ignore-installed \
    numpy scipy httpx fastapi uvicorn ruff
```

## Nemotron Nano Agent Architecture (V3 Decision)

**Why not a fleet coordinator LLM:** With 1 drone (validated) and 3 well-defined tools, the agent's job is anomaly reasoning, not fleet dispatch. A ReAct agent that reads thermal data, classifies anomalies, and looks up ASHRAE guidelines produces a concrete, testable decision chain.

**Why Nemotron Nano over local LLM:** The RTX 4090's 24GB VRAM is fully allocated to Isaac Sim (physics + rendering). Running a local LLM would require VRAM sharing, degrading simulation RTF. Nemotron Nano via NIM API has 3B active parameters — more than sufficient for 3-tool orchestration — and costs nothing during development (free API key).

**Why the evaluation harness matters:** "Nemotron Nano achieved 92% correct dispatch at 0.3s latency vs Llama 70B at 95% accuracy but 1.8s latency" is a quantitative artifact that serves both the CMU presentation (rigorous evaluation) and the HelioViews.ai pitch (cost-accuracy tradeoff at scale).

**Why single-drone is the right scope:** Multi-drone spawning is a 2-hour engineering task (namespaced prims + per-drone OODABackend instances). The hard problem is the decision loop, not the spawning. Day 12 stubs multi-drone as a stretch goal to prove the architecture extends.

## Wind Disturbance Model (AC Units)

```python
class ACWindZone:
    def __init__(self, position, direction, force_N=8.0, radius=3.0):
        self.position = np.array(position)
        self.direction = np.array(direction) / np.linalg.norm(direction)
        self.force_N = force_N
        self.radius = radius

    def compute_force(self, drone_position):
        displacement = drone_position - self.position
        dist = np.linalg.norm(displacement)
        if dist > self.radius or dist < 0.1:
            return np.zeros(3)
        falloff = 1.0 - (dist / self.radius)
        turbulence = np.random.normal(0, 0.3, 3)
        return self.direction * self.force_N * falloff + turbulence
```

## Temperature-Driven Rack Visualization

(Uses `omni.usd` API via `/isaac-sim/python.sh` — color ramp blue→green→yellow→red mapped to 20°C→65°C+)

## Palantir Foundry Ontology Design (Original Plan — Superseded for Day 7)

ServerRack, InspectionDrone, ThermalAlert, CoolingAction ontology types. Original Day 6-7 plan used a dual-path HTTP client (FastAPI mock on localhost:8000 + real Foundry REST API via httpx). This was first replaced by a planned native `omni.ui` dashboard (Day 7 v2) which was attempted and reverted due to Kit 107.3 quirks. Day 7 v3 (what shipped) uses an external React + TypeScript dashboard consuming a FastAPI SSE bridge — see the Day 7 block and `docs/day7-dashboard-specs-v3.md`. Real Palantir Foundry integration deferred to Day 12 stretch goal.

---

# PART 7: RISK REGISTER (Updated Through Day 6)


| Risk                                        | Probability  | Impact   | Mitigation                                              | Status             |
| ------------------------------------------- | ------------ | -------- | ------------------------------------------------------- | ------------------ |
| Isaac Sim container is Noble not Jammy      | **Happened** | High     | Use Jazzy, pip3, --break-system-packages                | **RESOLVED Day 1** |
| Docker Desktop conflicts                    | **Happened** | Medium   | Remove Docker Desktop, install Docker Engine            | **RESOLVED Day 1** |
| /mnt/c/ slow file I/O                       | **Happened** | Medium   | Migrate to WSL2 native ~/project/starlink               | **RESOLVED Day 1** |
| Two Python interpreters cause confusion     | **Happened** | Medium   | Document which Python for which task                    | **RESOLVED Day 1** |
| Drone spawn crash (NoneType stage)          | **Happened** | High     | simulation_app.update() + world.reset() before spawn    | **RESOLVED Day 2** |
| Docker GUI via WSLg/WebRTC                  | **Happened** | Medium   | Windows-native Isaac Sim for GUI; Docker stays headless | **RESOLVED Day 5** |
| Pegasus v5.1.0 incompatible                 | Low          | Critical | Verified imports + PID flight work Day 1-3              | **RESOLVED Day 3** |
| Palantir Dev Tier rate-limited              | Medium       | Low      | FastAPI mock always available                           | Open               |
| NIM API unavailable or slow                 | Medium       | Medium   | Retry logic + cached responses for eval harness         | Open               |
| Nemotron Nano insufficient for tool-calling | Low          | Medium   | Llama 3.1 70B on same NIM API as fallback               | Open               |
| 3 drones crash PhysX                        | Low          | Low      | Single-drone validated; multi-drone is Day 12 stretch   | **Deferred**       |
| Cesium tanks FPS                            | N/A          | N/A      | Cesium removed from scope (Day 12 stretch if time)      | **Descoped**       |
| Docker Engine doesn't auto-start            | Low          | Low      | Add `service docker start` to .bashrc                   | Open               |
| Rack mesh origin not at center             | **Happened** | High     | Bbox probe (`probe_rack_bbox.py`) + corrected layout    | **RESOLVED Day 6** |
| Drone flies through rack meshes            | **Happened** | High     | 12 PhysX collision boxes + drone sphere collider        | **RESOLVED Day 6** |
| Cross-aisle PID Z decay                    | **Happened** | Medium   | WaypointRouter + exit-node enforcement                  | **RESOLVED Day 6** |
| GUI-timing Z excursion (Windows only)      | Medium       | Low      | Emergency fallback recovers; Docker unaffected           | **Mitigated Day 6** |
| MDL shader warnings (Windows only)         | Medium       | None     | Cosmetic; NVIDIA asset MDL paths don't resolve on Windows | Open (TODO)        |


---

# PART 8: REFERENCE LINKS (Verified April 2026)

## Isaac Sim 5.1.0

- Docs: [https://docs.isaacsim.omniverse.nvidia.com/5.1.0/](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/)
- Python API: [https://docs.isaacsim.omniverse.nvidia.com/5.1.0/py/index.html](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/py/index.html)
- Standalone Python: [https://docs.isaacsim.omniverse.nvidia.com/5.1.0/python_scripting/manual_standalone_python.html](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/python_scripting/manual_standalone_python.html)
- Digital Twin: [https://docs.isaacsim.omniverse.nvidia.com/5.1.0/digital_twin/index.html](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/digital_twin/index.html)
- Warehouse Creator: [https://docs.isaacsim.omniverse.nvidia.com/5.1.0/digital_twin/warehouse_logistics/ext_omni_warehouse_creator.html](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/digital_twin/warehouse_logistics/ext_omni_warehouse_creator.html)
- ROS 2 Bridge: [https://docs.isaacsim.omniverse.nvidia.com/5.1.0/ros2_tutorials/index.html](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/ros2_tutorials/index.html)
- ROS 2 install: [https://docs.isaacsim.omniverse.nvidia.com/5.1.0/installation/install_ros.html](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/installation/install_ros.html)
- Performance: [https://docs.isaacsim.omniverse.nvidia.com/5.1.0/reference_material/sim_performance_optimization_handbook.html](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/reference_material/sim_performance_optimization_handbook.html)

## PhysX (Kit 107.0)

- Rigid Bodies: [https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/dev_guide/rigid_bodies_articulations/rigid_bodies.html](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/dev_guide/rigid_bodies_articulations/rigid_bodies.html)
- Python API: [https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/dev_guide/pythonapi.html](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/dev_guide/pythonapi.html)
- Collision: [https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/dev_guide/guides/collision_guide.html](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/dev_guide/guides/collision_guide.html)
- Simulation Control: [https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/dev_guide/simulation_control/simulation_control.html](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/dev_guide/simulation_control/simulation_control.html)

## Pegasus Simulator

- Docs: [https://pegasussimulator.github.io/PegasusSimulator/](https://pegasussimulator.github.io/PegasusSimulator/)
- GitHub: [https://github.com/PegasusSimulator/PegasusSimulator](https://github.com/PegasusSimulator/PegasusSimulator) (v5.1.0 tag)

## NVIDIA NIM API

- Nemotron Nano: [https://build.nvidia.com/nvidia/nemotron-3-nano-30b-a3b](https://build.nvidia.com/nvidia/nemotron-3-nano-30b-a3b)
- Llama 3.1 70B: [https://build.nvidia.com/meta/llama-3.1-70b-instruct](https://build.nvidia.com/meta/llama-3.1-70b-instruct)
- NIM API Docs: [https://docs.nvidia.com/nim/](https://docs.nvidia.com/nim/)

## Palantir Foundry

- Developer Portal: [https://www.palantir.com/developers/](https://www.palantir.com/developers/)
- API Reference: [https://www.palantir.com/docs/foundry/api-reference](https://www.palantir.com/docs/foundry/api-reference)

## NVIDIA Build

- USD Search: [https://build.nvidia.com/nvidia/usdsearch](https://build.nvidia.com/nvidia/usdsearch)
- Cosmos Reason2-8B: [https://build.nvidia.com/nvidia/cosmos-reason2-8b](https://build.nvidia.com/nvidia/cosmos-reason2-8b)

