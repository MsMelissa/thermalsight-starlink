"""ThermalAlert — dataclass contract for the thermal anomaly alert pipeline.

This is the shape both the OODA stack produces and the dashboard consumes.
Day 12 swaps the sink from the in-process AlertBus to the Palantir Foundry
REST adapter without changing this schema. Keep it frozen so accidental
mutation after publish is caught at write time, not in a debugger.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ThermalAlert:
    timestamp: float
    location: str
    rack_id: str
    temperature_c: float
    severity: str
    drone_id: str = "drone0"
    ooda_cycle_id: int = 0
