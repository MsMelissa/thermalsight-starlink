# ThermalSight Dashboard

Operator-facing `omni.ui` dashboard for Project Starlink's data center digital twin.

Two-layer view: plain-English Operator View (drone status, location, live temperature, safety hazard log) and Engineering Diagnostics (AI agent panel, collapsed by default for non-technical operators).

Consumes the `ThermalAlert` contract from `thermalsight_ooda.alerts` and receives alerts in-process via `AlertBus`. Day 12 swaps the sink to Palantir Foundry without reshaping the schema.

See `docs/day7-dashboard-specs-v2.md` in the project root for the full technical specification.

**Runtime:** Windows Isaac Sim 5.1.0 (Kit 107.3, Python 3.11). Headless Docker runs do not load this extension by design (`scripts/starlink_standalone.py` is dashboard-agnostic).
