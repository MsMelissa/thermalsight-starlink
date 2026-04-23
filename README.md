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

Three processes run side-by-side for the operator demo:

```bash
# 1. Isaac Sim launcher (Windows-native, writes results/events.jsonl)
python.bat C:\starlink_win\scripts\starlink_windows.py

# 2. FastAPI SSE bridge (WSL or Windows — tails events.jsonl)
pip install -r palantir_integration/requirements.txt
uvicorn palantir_integration.event_service:app --port 8100

# 3. React dashboard (WSL-native Node + Vite)
cd webapp && npm install && npm run dev
# → open http://localhost:5173 in Chrome
```

Vite dev server binds to `0.0.0.0:5173` for cross-origin reachability from Chrome-on-Windows → WSL. Do not change to localhost-only without also setting up WSL localhost forwarding.

Dashboard surfaces 6 panels (Drone Status, Live Temp, Spatial Telemetry,
Safety & Hazard Log, Mission Clock, Agent Diagnostics) and consumes the
`{event_type, payload}` wire format matching NVIDIA's
`omni.kit.livestream.messaging` — Day 12+ will swap SSE → OVAS with
zero schema change. See `docs/day7-dashboard-specs-v3.md`.

## Author

Mel Torres | CMU 12-831 | HelioViews.ai
