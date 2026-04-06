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
| 3 | PID tuning + camera/LiDAR/IMU + thermal model | Next |

## Quick Start

```bash
# WSL2 with Docker Engine + nvidia-container-toolkit
docker compose build
docker compose run starlink

# Inside container:
python scripts/starlink_standalone.py --headless --num-steps 500
```

## Author

Mel Torres | CMU 12-831 | HelioViews.ai
