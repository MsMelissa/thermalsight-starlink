"""Unit tests for OrientModule — state filtering and context fusion.

Runs without Isaac Sim or Pegasus. Pure Python tests.
Usage: python -m pytest tests/test_orient.py -v
"""

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from thermalsight_ooda.orient import OrientModule
from thermalsight_ooda.ooda_backend import OODAPhase


@pytest.fixture
def module():
    return OrientModule()


@pytest.fixture
def observation():
    return {
        "position": np.array([1.0, 2.0, 1.5]),
        "velocity": np.array([0.1, 0.0, 0.0]),
        "rotation": Rotation.identity(),
        "angular_velocity": np.zeros(3),
        "sensors": {},
    }


class TestOrientUpdate:
    def test_passthrough_fields(self, module, observation):
        """OrientModule preserves all observation fields."""
        result = module.update(observation, OODAPhase.PATROL, np.array([0.0, 0.0, 1.5]))
        assert np.allclose(result["position"], observation["position"])
        assert np.allclose(result["velocity"], observation["velocity"])
        assert result["sensors"] == {}

    def test_injects_phase(self, module, observation):
        """OrientModule injects current phase into oriented state."""
        result = module.update(observation, OODAPhase.INVESTIGATE, np.zeros(3))
        assert result["phase"] == OODAPhase.INVESTIGATE

    def test_injects_target(self, module, observation):
        """OrientModule injects target position into oriented state."""
        target = np.array([3.0, 4.0, 1.5])
        result = module.update(observation, OODAPhase.PATROL, target)
        assert np.allclose(result["target_position"], target)


class TestThermalAlert:
    def test_no_data_returns_none(self, module):
        """check_thermal_alert returns None when no thermal data provided."""
        assert module.check_thermal_alert() is None
        assert module.check_thermal_alert(thermal_data=None) is None

    def test_normal_temps_returns_none(self, module):
        """check_thermal_alert returns None when all racks are below threshold."""
        assert (
            module.check_thermal_alert(thermal_data={"rack_01": 60.0, "rack_02": 75.0})
            is None
        )

    def test_anomaly_returns_hottest(self, module):
        """check_thermal_alert returns the hottest rack above 85°C."""
        result = module.check_thermal_alert(
            thermal_data={"rack_01": 60.0, "rack_11": 90.0, "rack_12": 87.0}
        )
        assert result is not None
        assert result["rack_id"] == "rack_11"
        assert result["temperature"] == 90.0

    def test_update_includes_thermal_alert(self, module, observation):
        """OrientModule.update() includes thermal_alert in oriented state."""
        observation["thermal_data"] = {"rack_11": 90.0}
        result = module.update(observation, OODAPhase.PATROL, np.zeros(3))
        assert result["thermal_alert"] is not None
        assert result["thermal_alert"]["rack_id"] == "rack_11"
