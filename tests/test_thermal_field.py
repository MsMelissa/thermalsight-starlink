"""Unit tests for ThermalFieldNode and AmbientTempNode.

Runs without Isaac Sim or Pegasus. Pure numpy/pyyaml tests.
Usage: python -m pytest tests/test_thermal_field.py -v
"""

import pytest

from thermalsight_ooda.thermal_field_node import ThermalFieldNode
from thermalsight_ooda.ambient_temp_node import AmbientTempNode


CONFIG_PATH = "config/rack_layout.yaml"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def thermal_field():
    """ThermalFieldNode with default seed."""
    return ThermalFieldNode(CONFIG_PATH, seed=42)


@pytest.fixture
def ambient():
    """AmbientTempNode with default base temp."""
    return AmbientTempNode(base_temp_f=95.0)


# ---------------------------------------------------------------------------
# ThermalFieldNode tests
# ---------------------------------------------------------------------------


def test_temperature_bounds(thermal_field):
    """All rack temperatures stay within physical bounds [15, 120]°C."""
    for t in range(100):
        temps = thermal_field.step(dt=1.0, sim_time=float(t))
        for rid, temp in temps.items():
            assert 15.0 <= temp <= 120.0, f"{rid} out of bounds at t={t}: {temp:.1f}°C"


def test_rack_c3_anomaly(thermal_field):
    """Hot rack (rack_11) crosses 85°C anomaly threshold between t=35-55s."""
    crossed = False
    for t in range(60):
        temps = thermal_field.step(dt=1.0, sim_time=float(t))
        if temps["rack_11"] > 85.0:
            crossed = True
            assert 35 <= t <= 55, f"rack_11 crossed 85°C at unexpected time t={t}s"
            break
    assert crossed, "rack_11 never crossed 85°C anomaly threshold within 60s"


def test_get_anomalies(thermal_field):
    """get_anomalies() returns rack_11 after it crosses the threshold."""
    # Run to t=50s — rack_11 should be in anomaly
    for t in range(51):
        thermal_field.step(dt=1.0, sim_time=float(t))

    anomalies = thermal_field.get_anomalies()
    assert len(anomalies) >= 1, "Expected at least one anomaly at t=50s"

    rack_ids = [a["rack_id"] for a in anomalies]
    assert "rack_11" in rack_ids

    # Verify anomaly dict structure
    anomaly = next(a for a in anomalies if a["rack_id"] == "rack_11")
    assert anomaly["temperature"] > 85.0
    assert isinstance(anomaly["position"], list)
    assert len(anomaly["position"]) == 3


def test_status_transitions(thermal_field):
    """get_status() returns normal → warning → anomaly as rack_11 heats up."""
    statuses_seen = set()
    for t in range(55):
        thermal_field.step(dt=1.0, sim_time=float(t))
        status = thermal_field.get_status("rack_11")
        statuses_seen.add(status)

    assert "normal" in statuses_seen, "rack_11 should start in normal"
    assert "warning" in statuses_seen, "rack_11 should pass through warning"
    assert "anomaly" in statuses_seen, "rack_11 should reach anomaly"


def test_no_false_anomalies(thermal_field):
    """No rack other than rack_11 exceeds 80°C within 60s."""
    for t in range(61):
        temps = thermal_field.step(dt=1.0, sim_time=float(t))
        for rid, temp in temps.items():
            if rid != "rack_11":
                assert temp < 80.0, f"False anomaly: {rid}={temp:.1f}°C at t={t}s"


def test_no_false_anomalies_with_ambient(thermal_field, ambient):
    """No rack other than rack_11 exceeds 80°C even with ambient extreme cycling."""
    for t in range(71):
        extreme = ambient.is_extreme_heat(float(t))
        temps = thermal_field.step(dt=1.0, sim_time=float(t), ambient_extreme=extreme)
        for rid, temp in temps.items():
            if rid != "rack_11":
                assert temp < 80.0, (
                    f"False anomaly with ambient cycling: {rid}={temp:.1f}°C at t={t}s"
                )


def test_ambient_extreme_heat(ambient):
    """AmbientTempNode sinusoid crosses 100°F threshold and returns correctly."""
    has_extreme = False
    has_normal = False

    for t in range(121):
        sim_time = float(t)
        temp_f = ambient.get_temperature_f(sim_time)
        extreme = ambient.is_extreme_heat(sim_time)

        # Verify consistency
        assert extreme == (temp_f > 100.0)

        if extreme:
            has_extreme = True
        else:
            has_normal = True

        # Verify Celsius conversion
        temp_c = ambient.get_temperature_c(sim_time)
        expected_c = (temp_f - 32.0) * 5.0 / 9.0
        assert abs(temp_c - expected_c) < 1e-10

    assert has_extreme, "Ambient should cross 100°F at some point"
    assert has_normal, "Ambient should be below 100°F at some point"


def test_deterministic_seed():
    """Same seed produces identical trajectories across two instances."""
    tf1 = ThermalFieldNode(CONFIG_PATH, seed=42)
    tf2 = ThermalFieldNode(CONFIG_PATH, seed=42)

    for t in range(50):
        temps1 = tf1.step(dt=1.0, sim_time=float(t))
        temps2 = tf2.step(dt=1.0, sim_time=float(t))

        for rid in temps1:
            assert abs(temps1[rid] - temps2[rid]) < 1e-10, (
                f"Determinism failed for {rid} at t={t}: "
                f"{temps1[rid]:.6f} != {temps2[rid]:.6f}"
            )

    # Different seed should produce different trajectories
    tf3 = ThermalFieldNode(CONFIG_PATH, seed=99)
    temps3 = {}
    for t in range(50):
        temps3 = tf3.step(dt=1.0, sim_time=float(t))

    diffs = [abs(temps1[rid] - temps3[rid]) for rid in temps1]
    assert max(diffs) > 1.0, "Different seeds should produce different trajectories"
