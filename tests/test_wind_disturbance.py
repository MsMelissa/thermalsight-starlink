"""Unit tests for wind_disturbance.py — ACWindZone and WindDisturbanceManager.

Run outside Docker (no Isaac Sim required):
    python -m pytest tests/test_wind_disturbance.py -v

Run inside Docker:
    /isaac-sim/python.sh -m pytest tests/test_wind_disturbance.py -v
"""

import os
import tempfile

import numpy as np
import pytest
import yaml

import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from thermalsight_ooda.wind_disturbance import ACWindZone, WindDisturbanceManager


# ===========================================================================
# ACWindZone tests
# ===========================================================================


class TestACWindZone:
    """Tests for individual AC wind zone force computation."""

    def setup_method(self):
        self.zone = ACWindZone(
            position=[0.0, 0.0, 1.0],
            direction=[0.0, 1.0, 0.0],
            force_N=8.0,
            radius=3.0,
        )

    def test_zero_force_outside_radius(self):
        """Drone outside radius should get zero force."""
        pos = np.array([0.0, 5.0, 1.0])  # 5m away, radius is 3m
        force = self.zone.compute_force(pos)
        assert np.allclose(force, 0.0, atol=0.5)  # turbulence might add noise

        # Well outside — even turbulence is zero
        pos_far = np.array([0.0, 100.0, 1.0])
        force_far = self.zone.compute_force(pos_far)
        np.testing.assert_array_equal(force_far, np.zeros(3))

    def test_zero_force_too_close(self):
        """Drone at AC position (< 0.1m) should get zero force."""
        pos = np.array([0.0, 0.0, 1.0])  # exactly at AC
        force = self.zone.compute_force(pos)
        np.testing.assert_array_equal(force, np.zeros(3))

    def test_force_decreases_with_distance(self):
        """Force magnitude should decrease as drone moves away from AC."""
        np.random.seed(42)
        # Average over many samples to smooth out turbulence
        n = 200
        forces_near = np.array(
            [self.zone.compute_force(np.array([0.0, 0.5, 1.0])) for _ in range(n)]
        )
        forces_mid = np.array(
            [self.zone.compute_force(np.array([0.0, 1.5, 1.0])) for _ in range(n)]
        )
        forces_far = np.array(
            [self.zone.compute_force(np.array([0.0, 2.5, 1.0])) for _ in range(n)]
        )

        mag_near = np.mean(np.linalg.norm(forces_near, axis=1))
        mag_mid = np.mean(np.linalg.norm(forces_mid, axis=1))
        mag_far = np.mean(np.linalg.norm(forces_far, axis=1))

        assert mag_near > mag_mid > mag_far

    def test_force_direction_aligned_with_ac(self):
        """Average force direction should align with AC blow direction."""
        np.random.seed(42)
        n = 500
        forces = np.array(
            [self.zone.compute_force(np.array([0.0, 1.0, 1.0])) for _ in range(n)]
        )
        avg_force = np.mean(forces, axis=0)
        # Normalize
        avg_dir = avg_force / np.linalg.norm(avg_force)
        # Should mostly point in +Y (the AC direction)
        assert avg_dir[1] > 0.9

    def test_force_at_boundary(self):
        """Force at exact radius edge should be nearly zero (just turbulence)."""
        np.random.seed(42)
        pos = np.array([0.0, 3.0, 1.0])  # exactly at radius
        force = self.zone.compute_force(pos)
        # At radius edge, falloff = 0, so only turbulence remains
        # But dist == radius triggers the > radius check, so should be zero
        np.testing.assert_array_equal(force, np.zeros(3))


# ===========================================================================
# WindDisturbanceManager tests
# ===========================================================================


class TestWindDisturbanceManager:
    """Tests for multi-zone wind aggregation."""

    def _make_config(self, ac_units):
        """Create a temp YAML config with given AC units."""
        config = {"racks": [], "ac_units": ac_units}
        fd, path = tempfile.mkstemp(suffix=".yaml")
        with os.fdopen(fd, "w") as f:
            yaml.dump(config, f)
        return path

    def test_loads_zones_from_yaml(self):
        """Manager should load AC zones from YAML config."""
        config_path = self._make_config(
            [
                {
                    "id": "ac_01",
                    "position": [0, 0, 1],
                    "direction": [1, 0, 0],
                    "force_N": 5.0,
                    "radius": 2.0,
                },
                {
                    "id": "ac_02",
                    "position": [5, 0, 1],
                    "direction": [0, 1, 0],
                    "force_N": 8.0,
                    "radius": 3.0,
                },
            ]
        )
        try:
            mgr = WindDisturbanceManager(config_path=config_path)
            assert len(mgr.zones) == 2
            assert mgr.zones[0].force_N == 5.0
            assert mgr.zones[1].radius == 3.0
        finally:
            os.unlink(config_path)

    def test_aggregates_multiple_zones(self):
        """Net force should be sum of all zones affecting the position."""
        np.random.seed(42)
        config_path = self._make_config(
            [
                {
                    "id": "ac_01",
                    "position": [0, 0, 1],
                    "direction": [1, 0, 0],
                    "force_N": 6.0,
                    "radius": 3.0,
                },
                {
                    "id": "ac_02",
                    "position": [2, 0, 1],
                    "direction": [-1, 0, 0],
                    "force_N": 6.0,
                    "radius": 3.0,
                },
            ]
        )
        try:
            mgr = WindDisturbanceManager(config_path=config_path)
            # Position equidistant from both ACs — forces partially cancel
            pos = np.array([1.0, 0.0, 1.0])
            n = 500
            forces = np.array([mgr.compute_net_force(pos) for _ in range(n)])
            avg = np.mean(forces, axis=0)
            # X components should roughly cancel (opposing directions)
            assert abs(avg[0]) < 1.0  # residual from turbulence only
        finally:
            os.unlink(config_path)

    def test_no_config_file(self):
        """Manager should handle missing config gracefully."""
        mgr = WindDisturbanceManager(config_path="/nonexistent/path.yaml")
        assert len(mgr.zones) == 0
        force = mgr.compute_net_force(np.array([0.0, 0.0, 0.0]))
        np.testing.assert_array_equal(force, np.zeros(3))

    def test_empty_zones(self):
        """Manager with no AC units returns zero force."""
        config_path = self._make_config([])
        try:
            mgr = WindDisturbanceManager(config_path=config_path)
            force = mgr.compute_net_force(np.array([1.0, 2.0, 3.0]))
            np.testing.assert_array_equal(force, np.zeros(3))
        finally:
            os.unlink(config_path)
