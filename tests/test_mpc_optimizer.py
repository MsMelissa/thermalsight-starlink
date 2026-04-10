"""Unit tests for ThermalMPCOptimizer — analytical cooling action recommender.

Pure numpy tests — no Isaac Sim required.
Usage: python -m pytest tests/test_mpc_optimizer.py -v
"""

from thermalsight_ooda.mpc_optimizer import ThermalMPCOptimizer


def test_normal_rack():
    """Normal rack (40°C) → boost ≈ 1.0, low cost."""
    mpc = ThermalMPCOptimizer(target_temp=75.0, max_cooling_boost=2.0)
    result = mpc.compute_cooling_action("rack_01", 40.0, ambient_temp_f=95.0)

    assert result["rack_id"] == "rack_01"
    assert result["cooling_boost"] == 1.0
    assert result["cost_value"] > 0  # (40-75)^2 = 1225
    assert "nominal" in result["recommended_action"]


def test_warning_rack():
    """Warning rack (82°C) → boost > 1.0, moderate cost."""
    mpc = ThermalMPCOptimizer(target_temp=75.0, max_cooling_boost=2.0)
    result = mpc.compute_cooling_action("rack_07", 82.0, ambient_temp_f=95.0)

    assert result["cooling_boost"] > 1.0
    assert result["cooling_boost"] < 1.5
    # Cost should be moderate: (82-75)^2 = 49 + small effort penalty
    assert 40 < result["cost_value"] < 60


def test_anomaly_rack():
    """Anomaly rack (90°C) → boost near max, high cost."""
    mpc = ThermalMPCOptimizer(target_temp=75.0, max_cooling_boost=2.0)
    result = mpc.compute_cooling_action("rack_11", 90.0, ambient_temp_f=95.0)

    assert result["cooling_boost"] > 1.3
    # Cost should be high: (90-75)^2 = 225 + effort penalty
    assert result["cost_value"] > 200
    assert (
        "aggressive" in result["recommended_action"]
        or "increase" in result["recommended_action"]
    )


def test_ambient_correction():
    """Same temp with ambient > 100°F → higher boost than normal ambient."""
    mpc = ThermalMPCOptimizer(target_temp=75.0, max_cooling_boost=2.0)

    normal = mpc.compute_cooling_action("rack_11", 85.0, ambient_temp_f=95.0)
    extreme = mpc.compute_cooling_action("rack_11", 85.0, ambient_temp_f=105.0)

    assert extreme["cooling_boost"] > normal["cooling_boost"]


def test_boost_clamped():
    """Boost never exceeds max_cooling_boost regardless of inputs."""
    mpc = ThermalMPCOptimizer(target_temp=75.0, max_cooling_boost=2.0)

    # Very hot rack + extreme ambient
    result = mpc.compute_cooling_action("rack_11", 120.0, ambient_temp_f=110.0)
    assert result["cooling_boost"] <= 2.0

    # Even with lower max
    mpc_tight = ThermalMPCOptimizer(target_temp=75.0, max_cooling_boost=1.5)
    result2 = mpc_tight.compute_cooling_action("rack_11", 120.0, ambient_temp_f=110.0)
    assert result2["cooling_boost"] <= 1.5
