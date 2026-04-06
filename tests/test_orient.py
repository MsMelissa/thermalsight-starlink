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
    def test_stub_returns_none(self, module):
        """Day 3 stub: check_thermal_alert always returns None."""
        assert module.check_thermal_alert() is None
        assert module.check_thermal_alert(thermal_data={"rack_C3": 90.0}) is None
