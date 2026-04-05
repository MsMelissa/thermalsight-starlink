# Day 1 — Environment Setup

**Date:** 2026-04-05
**Session:** Docker + Isaac Sim + Pegasus

## Prompts

1. **Day 1 kick-off:** "Ready to start Day 1."
2. **Clarification:** "Please do not try to execute everything. Tell me what I need to be creating in Isaac Sim."
3. **Launch config:** "Detect my project's dev servers and save configurations to .claude/launch.json"

## Actions Taken

### Session A: Docker + Isaac Sim
- Rewrote Dockerfile: full Isaac Sim 5.1.0 NGC base + ROS 2 Humble + Python deps
- Rewrote docker-compose.yml: GPU passthrough, volume mounts, Isaac Sim ports, Palantir mock service
- Updated requirements.txt: added pydantic, pyyaml, pytest, version constraints

### Session B: Pegasus v5.1.0
- Created scripts/setup_pegasus.sh: git submodule add + checkout v5.1.0 + pip install
- Researched Pegasus Backend class API (update_state, update_sensor, input_reference, update)

### Session C: Standalone Launcher + Validation
- Rewrote scripts/starlink_standalone.py: correct Isaac Sim 5.1.0 API (SimulationApp first, then imports)
- Rewrote thermalsight_ooda/ooda_backend.py: proper Pegasus Backend interface with PID stub
- Created scripts/validate_environment.py: checks Python, GPU, Isaac Sim, Pegasus, ROS 2, pip deps
- Created docs/setup-guide.md: step-by-step runbook for Day 1 on WSL2 + RTX 4090

### Infrastructure
- Created .claude/launch.json: palantir-mock (port 8000) + starlink-sim (port 8211)

## Research Findings

### Isaac Sim 5.1.0 API (from research agent)
- `from isaacsim import SimulationApp` MUST be first import (before any Omniverse imports)
- `isaacsim.core.api.World` replaces legacy `omni.isaac.core.World`
- World(physics_dt=1/50, rendering_dt=1/30) creates PhysicsScene automatically
- USD stage loaded via `omni.usd.get_context().open_stage(path)`

### Pegasus v5.1.0 Backend (from research agent)
- Backend base class at: pegasus.simulator.logic.backends.backend.Backend
- Must implement: update_state(state), update_sensor(sensor_type, data), input_reference(), update(dt)
- State object has: position, attitude, linear_velocity, linear_body_velocity, angular_velocity
- Multirotor accepts backends list: config.backends = [ooda_backend, ros2_backend]
- ROS2Backend(vehicle_id=0, namespace="drone0") for telemetry publishing

## Notes
- Code written but NOT executed — Mel runs on RTX 4090 / WSL2 / Docker
- Pegasus submodule not yet cloned (requires git from WSL2 host)
- OODABackend has basic PID stub; full implementation in Day 3
