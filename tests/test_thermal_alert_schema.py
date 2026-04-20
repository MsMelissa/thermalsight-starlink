"""Schema tests for ThermalAlert.

Verifies the dataclass contract that all downstream consumers bind to —
OODA producer, Day 7 v3 Pandora WebRTC data channel, Day 12 Palantir
Foundry adapter. If a field is renamed or removed, these tests break
first — upstream consumers break second.
"""

from dataclasses import FrozenInstanceError, fields

import pytest

from thermalsight_ooda.alerts import ThermalAlert


def test_required_fields_present():
    names = {f.name for f in fields(ThermalAlert)}
    assert names == {
        "timestamp",
        "location",
        "rack_id",
        "temperature_c",
        "severity",
        "drone_id",
        "ooda_cycle_id",
    }


def test_default_values():
    alert = ThermalAlert(
        timestamp=1234.5,
        location="Row C",
        rack_id="rack_11",
        temperature_c=86.1,
        severity="CRITICAL",
    )
    assert alert.drone_id == "drone0"
    assert alert.ooda_cycle_id == 0


def test_frozen_rejects_mutation():
    alert = ThermalAlert(
        timestamp=0.0,
        location="Row C",
        rack_id="rack_11",
        temperature_c=86.1,
        severity="CRITICAL",
    )
    with pytest.raises(FrozenInstanceError):
        alert.temperature_c = 90.0  # type: ignore[misc]


def test_severity_values_accepted():
    for sev in ("WARNING", "CRITICAL"):
        alert = ThermalAlert(
            timestamp=0.0,
            location="Row C",
            rack_id="rack_11",
            temperature_c=80.0,
            severity=sev,
        )
        assert alert.severity == sev


def test_field_types_round_trip():
    alert = ThermalAlert(
        timestamp=1700000000.0,
        location="Aisle A-B",
        rack_id="rack_11",
        temperature_c=86.1,
        severity="CRITICAL",
        drone_id="drone0",
        ooda_cycle_id=7,
    )
    assert isinstance(alert.timestamp, float)
    assert isinstance(alert.location, str)
    assert isinstance(alert.rack_id, str)
    assert isinstance(alert.temperature_c, float)
    assert isinstance(alert.severity, str)
    assert isinstance(alert.drone_id, str)
    assert isinstance(alert.ooda_cycle_id, int)
