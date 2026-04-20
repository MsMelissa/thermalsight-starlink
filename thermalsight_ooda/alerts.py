"""ThermalAlert — transport-agnostic dataclass for thermal anomaly events.

Schema shared between the OODA stack (producer) and any downstream
consumer. Day 7 v2 attempted an in-process AlertBus inside an omni.ui
extension; that architecture was abandoned after hitting four distinct
Kit 107.3 quirks (see docs/day7-retrospective.md). Day 7 v3 uses the
NVIDIA GTC 2026 Pandora pattern: Kit publishes alerts to a WebRTC data
channel, the React/TypeScript frontend consumes the same JSON payload
produced by serializing this dataclass.

Frozen so accidental mutation after publish is caught at write time,
not in a debugger. Field set is preserved verbatim from v2 so WebRTC
consumers can match the earlier in-process subscriber shape.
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
