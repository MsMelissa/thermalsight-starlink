# Project Starlink — Complete Technical Package (V4)

## Multi-Drone Data Center Digital Twin | HelioViews.ai Foundation

**Author:** Mel Torres | CMU 12-831 + HelioViews.ai | April 2026
**Project Path:** `~/project/starlink` (WSL2 native ext4 — NOT /mnt/c/)
**V4 Updated:** April 17, 2026 — Day 6 complete: bbox-measured geometry, multi-aisle PhysX collision, aisle-aware WaypointRouter, fault-tolerant fallback (dual-runtime validated). Day 7 redirected to native omni.ui dashboard (replaces FastAPI + httpx). Real Palantir Foundry integration at Day 12 stretch.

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
- Original Day 6 Objective B (Palantir integration via FastAPI + httpx) redirected to Day 7 as native `omni.ui` dashboard.

**Commit:** `"Day 6: Visual validation + multi-aisle PhysX — bbox-measured geometry, aisle-aware routing, PhysX collision, fault-tolerant fallback validated dual-runtime"`

### Day 7: Native omni.ui Operational Dashboard + Mock Alert System (6h)

**Objective:** In-sim `omni.ui` extension (`thermalsight_dashboard`) serves as operator-facing "Single Pane of Glass" — replaces the original FastAPI + httpx Palantir architecture with native, zero-latency in-process Python callbacks.

- `thermalsight_dashboard` Omniverse Kit extension loaded inside Isaac Sim 5.1.0 (replaces standalone Streamlit/FastAPI — single-process, tight physics-step coupling)
- `omni.ui.VStack` layout: Drone Status panel (PATROL="Routine Scan", INVESTIGATE="Checking Hotspot", RETURN="Returning to Base"), Spatial Telemetry aisle label (bold, updates from physics-step subscription), Live Temperature readout (green < 85C, red >= 85C), Safety & Hazard Log (`ScrollingFrame` with mock Palantir-ontology-shaped alert cards)
- Spatial telemetry: `omni.physx` physics-step subscription, throttled every 10 frames, maps drone X-coordinate to aisle zones using Day 6 `WaypointRouter.current_aisle()` geometry
- Mock alert trigger: in-process Python callback from `DecideModule` during INVESTIGATE — payload includes timestamp, location, rack_id, temperature, severity. No HTTP, no CORS, no network latency.
- Target audience: non-technical construction and safety workers. Plain English terminology, highly visible hazard warnings.
- 5-hour sprint budget. See `docs/Proposed-Day7-V1.md` for full technical specification.

**Commit:** `"Day 7: omni.ui dashboard + mock alert system + spatial aisle telemetry"`

## Phase 3: Thermal Agent + Validation (Days 8-10) **Sun 4/12 - Tues 4/14**

### Day 8: Nemotron Nano Thermal Agent — Tool Definitions + ReAct Loop (6h) **Sun**

**Objective:** LLM-driven thermal anomaly decision agent using Nemotron Nano via NIM API.

- Agent architecture: Thermal Anomaly Decision Agent (ReAct pattern, not fleet coordinator)
- Model: `nvidia/nemotron-3-nano-30b-a3b` via NIM API (free key from build.nvidia.com)
- Zero local hosting — RTX 4090 stays dedicated to Isaac Sim physics/rendering
- 3 registered tools: `get_thermal_readings`, `classify_anomaly`, `lookup_ashrae_guideline`
- ReAct prompt template: Observation → Thought → Action → Observation loop
- Agent node polls thermal field at 0.2Hz, invokes NIM API, dispatches investigation command
- Single-drone dispatch (architecture supports fleet expansion — documented in future work)

**Commit:** `"Day 8: Nemotron Nano thermal agent — ReAct loop + 3 tools via NIM API"`

### Day 9: Agent Integration + 8 Thermal Scenarios (6h) **Sun/Mon**

**Objective:** Agent wired into simulation. Validated against 8 scripted thermal scenarios.

- Wire agent_node into starlink_standalone.py simulation loop
- 8 scenarios: single anomaly, no anomaly, dual simultaneous, slow drift, ambient spike, false positive, rapid spike, post-cooling verification
- Results captured as JSON: scenario, agent decision, correctness, latency, reasoning chain
- Target: >90% correct dispatch decisions across all 8 scenarios

**Commit:** `"Day 9: Agent integration — 8 thermal scenarios validated"`

### Day 10: Evaluation Harness — Nemotron Nano vs Llama 70B (6h) **Mon/Tues**

**Objective:** Quantitative accuracy-latency tradeoff analysis. Portfolio-grade artifact.

- Evaluation harness: `scripts/run_agent_eval.py` — all 8 scenarios against both models
- Model A: `nvidia/nemotron-3-nano-30b-a3b` (Nemotron Nano, 3B active params)
- Model B: `meta/llama-3.1-70b-instruct` (Llama 3.1 70B, also on NIM API)
- Metrics: accuracy (%), mean latency (ms), p95 latency, tool call count, reasoning chain length
- Output: `results/agent_eval_results.json` + `results/agent_eval_summary.md`
- Target artifact: "Nemotron Nano achieved X% at Y ms vs Llama 70B at X% at Y ms"

**Commit:** `"Day 10: Agent evaluation — Nemotron Nano vs Llama 70B accuracy-latency tradeoff"`

## Phase 4: Polish (Days 11-12) **Wed 4/15 and Thurs 4/16**

### Day 11: Documentation + Demo (6h)

- Architecture document (`docs/architecture.md`) — system diagram, data flow, component interactions
- README rewrite — portfolio-quality project overview with screenshots
- Demo script: end-to-end run with narrated console output
- Windows Isaac Sim screen recording: full OODA cycle (patrol → detect → investigate → return)
- Dashboard screenshot/recording showing live metrics during anomaly

### Day 12: Stretch Goals (6h)

- Multi-drone spawn (3 drones, namespaced) — demonstrate architecture scales
- Fleet dispatch logic in agent (agent chooses which drone based on proximity)
- Performance profiling: RTF measurement with 1 vs 3 drones
- **Real Palantir Foundry integration:** Replace mock-only path in `PalantirClient` with true dual-path client. Palantir Developer Tier signup, Ontology creation (ServerRack, InspectionDrone, ThermalAlert, CoolingAction), OAuth 2.0 authentication, REST API + OSDK wiring. Client tries real Foundry first, falls back to mock. Target alert latency: <1 second from anomaly detection to Foundry write. This upgrades Day 7's mock alert pipeline to real enterprise integration without changing the dashboard contract.
- If time: degraded-input robustness check (noisy temps, missing readings) on agent eval
- Final polish, edge case fixes, README badges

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
├── deps/thermalsight_dashboard/        # Day 7 — native omni.ui extension (replaces Streamlit)
│   └── ...                            # omni.ext.IExt lifecycle, omni.ui panels, in-process callbacks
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

ServerRack, InspectionDrone, ThermalAlert, CoolingAction ontology types. Original Day 6-7 plan used a dual-path HTTP client (FastAPI mock on localhost:8000 + real Foundry REST API via httpx). This was replaced by a native `omni.ui` dashboard with in-process Python callbacks for Day 7 (zero HTTP, zero network latency). Real Palantir Foundry integration deferred to Day 12 stretch goal.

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

