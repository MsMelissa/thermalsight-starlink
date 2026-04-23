# Project Starlink

Autonomous drone fleet digital twin for Stargate-class data center thermal monitoring.

**Foundation codebase for [HelioViews.ai](https://helioviews.ai)**

## Stack

| Layer | Technology | Version |
|-------|-----------|---------|
| Simulation | NVIDIA Isaac Sim | 5.1.0 |
| Flight Dynamics | Pegasus Simulator | v5.1.0 |
| Middleware | ROS 2 Jazzy (bundled rclpy) | Jazzy Jalisco |
| Geospatial | Cesium for Omniverse | 0.27.0 |
| AI Planning | NeMo Agent Toolkit | 1.5.x |
| Data Platform | Palantir Foundry | Developer Tier |
| GPU | NVIDIA RTX 4090 | Driver 581.95+ |

## Architecture

OODA decision loop at three timescales:
1. **PID Flight Controller** (50 Hz) — position tracking + disturbance rejection
2. **MPC Thermal Optimizer** (on-event) — per-rack cooling optimization
3. **NeMo Agent** (0.2 Hz) — fleet-level mission planning via LLM tool calling

## Progress

| Day | Milestone | Status |
|-----|-----------|--------|
| 0 | Project scaffolding | Done |
| 1 | Isaac Sim 5.1 + Pegasus v5.1 + ROS 2 Jazzy environment | Done |
| 2 | ROS 2 bridge + OmniGraph sensor pipeline verified | Done |
| 3 | OODABackend — drone flies under PID control | Done |
| 4 | Data center scene + AC wind + thermal visualization + PUE | Done |
| 5 | Full stochastic thermal model + INVESTIGATE phase | Next |

## Quick Start

```bash
# WSL2 with Docker Engine + nvidia-container-toolkit
docker compose build
docker compose run starlink

# Build the datacenter scene (one-time):
/isaac-sim/python.sh scripts/build_datacenter_scene.py

# Run simulation with scene + wind + thermal feedback:
/isaac-sim/python.sh scripts/starlink_standalone.py --headless --num-steps 1000

# Validate hover (after sim completes):
/isaac-sim/python.sh scripts/validate_hover.py --log logs/ooda_flight_log.npz
```

## Asset Setup

The NVIDIA datacenter USD assets (~244MB selective copy) are required but not committed to git.
See `docs/setup-guide.md` § "Day 4 Asset Setup" for copy instructions.

## Dashboard (Day 7 — Pandora-hybrid)

Three processes run side-by-side for the operator demo. Port 8100 is **not** mapped in `docker-compose.yml`, so the FastAPI bridge runs on the **WSL host**, not inside the container. Chrome on Windows reaches `localhost:5173` and `localhost:8100` via WSL localhost forwarding.

### One-time prerequisites

```bash
# WSL — FastAPI stack (user-site, no sudo)
python3 -m pip install --user -r palantir_integration/requirements.txt

# WSL — Node via nvm for Vite (WSL-native, not Windows interop)
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.7/install.sh | bash
source ~/.bashrc
nvm install --lts
```

### Run (three terminals)

```bash
# Terminal 1 — WSL — FastAPI SSE bridge on :8100
cd ~/project/starlink
STARLINK_EVENTS_LOG=/mnt/c/starlink_win/results/events.jsonl \
  python3 -m uvicorn palantir_integration.event_service:app \
  --host 0.0.0.0 --port 8100

# Terminal 2 — WSL — React dashboard on :5173
cd ~/project/starlink/webapp
export NVM_DIR="$HOME/.nvm" && . "$NVM_DIR/nvm.sh"
npm install              # first run only
npm run dev
# → open http://localhost:5173 in Chrome
```

```powershell
# Terminal 3 — Windows PowerShell — Isaac Sim launcher
cd C:\isaacsim
.\python.bat C:\starlink_win\scripts\starlink_windows.py --num-steps 5000 --seed 42
```

Start order doesn't matter: the SSE bridge is rotation-aware (detects rename+recreate on both ext4 and WSL v9fs `/mnt/c/`) and reopens the new file automatically when Isaac Sim launches. `--seed 42` gives a deterministic replay (byte-identical `events.jsonl` across launches) — useful for video recording and gate verification.

Vite dev server binds to `0.0.0.0:5173` for cross-origin reachability from Chrome-on-Windows → WSL. Do not change to localhost-only without also setting up WSL localhost forwarding.

### What the dashboard shows

Six panels in Operator View (always expanded): Drone Status, Live Temperature, Spatial Telemetry, Safety & Hazard Log. Engineering Diagnostics is a collapsible `<details>` section containing Mission Clock + Agent Diagnostics.

Events use the `{event_type, payload}` wire format matching NVIDIA's `omni.kit.livestream.messaging` extension — Day 12+ will swap SSE → OVAS (Omniverse Kit App Streaming) with zero schema change. See `docs/day7-dashboard-specs-v3.md` for the full spec and `CLAUDE.md § Dashboard Architecture` for the current component map.

## Author

Mel Torres | CMU 12-831 | HelioViews.ai
