"""Integration test — OODABackend emits the 4 Pandora-hybrid event types.

Runs headless in Docker with the same stub-Backend path that Day 6's
``test_ooda_integration.py`` uses (see that file's line 4-5 comment):
``OODABackend(vehicle_id=0)`` instantiates without Pegasus or Isaac Sim.

Drives a PATROL → INVESTIGATE cycle with a synthetic thermal anomaly
and asserts the JSONL stream contains:

    - exactly one ``thermal_alert`` with severity=CRITICAL, cycle_id=1
    - at least one ``phase_change`` with from=PATROL, to=INVESTIGATE
    - exactly one ``agent_diagnostic`` with state=INITIATING_EVALUATION
    - at least one ``telemetry`` snapshot with valid shape

Usage: python -m pytest tests/test_ooda_event_integration.py -v
"""

import json

import numpy as np

from thermalsight_ooda.event_emitter import EventEmitter
from thermalsight_ooda.ooda_backend import OODABackend, OODAPhase
from thermalsight_ooda.waypoint_router import WaypointRouter


PATROL_WAYPOINTS = [
    np.array([1.2108, -1.8, 1.5]),
    np.array([1.2108, 1.8, 1.5]),
    np.array([3.6324, 1.8, 1.5]),
    np.array([3.6324, -1.8, 1.5]),
]
INVESTIGATE_POSITIONS = {"rack_11": [3.6324, 0.3268, 1.5]}
INVESTIGATE_AISLES = {"rack_11": 2}
AISLE2 = PATROL_WAYPOINTS[2]
RACK_11_TARGET = np.array(INVESTIGATE_POSITIONS["rack_11"])


class FakeState:
    def __init__(self, position):
        self.position = np.array(position)
        self.linear_velocity = np.zeros(3)
        self.attitude = [0, 0, 0, 1]
        self.angular_velocity = np.zeros(3)


def _make_backend(emitter):
    backend = OODABackend(vehicle_id=0, event_emitter=emitter)
    backend._patrol_waypoints = [wp.copy() for wp in PATROL_WAYPOINTS]
    backend._target_position = PATROL_WAYPOINTS[0].copy()
    backend.set_investigate_positions(INVESTIGATE_POSITIONS)
    backend.set_investigate_aisles(INVESTIGATE_AISLES)
    backend.set_router(WaypointRouter())
    return backend


def _tick(backend, position, dt=0.02):
    backend.update_state(FakeState(position))
    backend.update(dt)


def _advance(backend, position, seconds, dt=0.02):
    for _ in range(int(seconds / dt)):
        _tick(backend, position, dt)


def _read_events(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_ooda_emits_all_four_event_types(tmp_path):
    log_path = tmp_path / "events.jsonl"
    emitter = EventEmitter(log_path)
    backend = _make_backend(emitter)

    # PATROL for 1s — no thermal data, should accumulate telemetry only
    _advance(backend, AISLE2, seconds=1.0)

    # Raise rack_11 above the 85°C CRITICAL threshold; one tick triggers transition
    backend.set_thermal_data({"rack_11": 90.0, "rack_01": 40.0})
    _tick(backend, AISLE2)
    assert backend.phase == OODAPhase.INVESTIGATE

    # Dwell at target long enough to complete the INVESTIGATE → RETURN transition
    _advance(backend, RACK_11_TARGET, seconds=4.0)
    assert backend.phase == OODAPhase.RETURN

    emitter.close()
    events = _read_events(log_path)
    by_type = {}
    for ev in events:
        by_type.setdefault(ev["event_type"], []).append(ev["payload"])

    # --- thermal_alert: exactly one, CRITICAL, cycle 1, correct location string
    thermal_alerts = by_type.get("thermal_alert", [])
    assert len(thermal_alerts) == 1, f"Expected 1 thermal_alert, got {thermal_alerts}"
    alert = thermal_alerts[0]
    assert alert["severity"] == "CRITICAL"
    assert alert["rack_id"] == "rack_11"
    assert alert["ooda_cycle_id"] == 1
    assert alert["drone_id"] == "drone0"
    assert alert["location"] == "Row C Aisle 2"
    assert alert["temperature_c"] >= 85.0

    # --- agent_diagnostic: exactly one, INITIATING_EVALUATION, cycle 1
    agent_events = by_type.get("agent_diagnostic", [])
    assert len(agent_events) == 1
    assert agent_events[0]["state"] == "INITIATING_EVALUATION"
    assert agent_events[0]["ooda_cycle_id"] == 1
    # Day 7 scaffold — remaining fields intentionally null
    assert agent_events[0]["recommendation"] is None
    assert agent_events[0]["latency_ms"] is None

    # --- phase_change: at least PATROL→INVESTIGATE + INVESTIGATE→RETURN
    phase_changes = by_type.get("phase_change", [])
    assert any(
        p["from"] == "PATROL"
        and p["to"] == "INVESTIGATE"
        and p["reason"] == "thermal_anomaly"
        and p["ooda_cycle_id"] == 1
        for p in phase_changes
    ), phase_changes
    assert any(
        p["from"] == "INVESTIGATE" and p["to"] == "RETURN" for p in phase_changes
    ), phase_changes

    # --- telemetry: multiple snapshots, correct shape, current_aisle set in aisle 2
    telemetry = by_type.get("telemetry", [])
    assert len(telemetry) >= 2
    sample = telemetry[-1]
    assert set(sample.keys()) >= {
        "timestamp",
        "drone_position",
        "current_aisle",
        "hot_rack",
        "ambient_f",
        "phase",
    }
    assert len(sample["drone_position"]) == 3
    # At rack_11 target we're in aisle 2 per WaypointRouter default aisle centers
    assert sample["hot_rack"] == {"id": "rack_11", "temperature_c": 90.0}
