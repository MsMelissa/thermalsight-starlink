"""Unit tests for DecideModule — PID controller + phase state machine.

Runs without Isaac Sim or Pegasus. Pure numpy/scipy math tests.
Usage: python -m pytest tests/test_decide.py -v
"""

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from thermalsight_ooda.decide import DecideModule, vee
from thermalsight_ooda.ooda_backend import OODAPhase


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def module():
    """DecideModule with default gains."""
    return DecideModule()


@pytest.fixture
def hover_state():
    """Vehicle at target, zero velocity — perfect hover."""
    return {
        "position": np.array([0.0, 0.0, 1.5]),
        "velocity": np.zeros(3),
        "rotation": Rotation.identity(),
        "angular_velocity": np.zeros(3),
        "target": np.array([0.0, 0.0, 1.5]),
    }


@pytest.fixture
def patrol_waypoints():
    """Standard Day 3 patrol waypoints."""
    return [
        np.array([0.0, 0.0, 1.5]),
        np.array([2.0, 0.0, 1.5]),
        np.array([2.0, 3.0, 1.5]),
        np.array([0.0, 3.0, 1.5]),
    ]


# ---------------------------------------------------------------------------
# Vee map tests
# ---------------------------------------------------------------------------


class TestVee:
    def test_identity(self):
        """vee of zero matrix is zero vector."""
        assert np.allclose(vee(np.zeros((3, 3))), np.zeros(3))

    def test_skew_symmetric(self):
        """vee extracts [1, 2, 3] from its skew-symmetric matrix."""
        # skew([1, 2, 3]) = [[0, -3, 2], [3, 0, -1], [-2, 1, 0]]
        S = np.array([[0, -3, 2], [3, 0, -1], [-2, 1, 0]], dtype=float)
        result = vee(S)
        assert np.allclose(result, [1.0, 2.0, 3.0])


# ---------------------------------------------------------------------------
# PID output tests
# ---------------------------------------------------------------------------


class TestPIDOutput:
    def test_gravity_compensation_at_hover(self, module, hover_state):
        """At target with zero velocity, thrust ≈ m*g, torque ≈ 0."""
        s = hover_state
        result = module.compute_control(
            s["position"],
            s["velocity"],
            s["rotation"],
            s["angular_velocity"],
            s["target"],
            dt=0.02,
        )
        # Thrust should be approximately m*g = 1.5 * 9.81 = 14.715 N
        assert abs(result["thrust"] - 1.5 * 9.81) < 0.5
        # Torque should be near zero
        assert np.linalg.norm(result["torque"]) < 0.1

    def test_positive_error_negative_force(self, module):
        """Position above target → downward corrective force (reduced thrust)."""
        result = module.compute_control(
            position=np.array([0.0, 0.0, 2.0]),  # above target
            velocity=np.zeros(3),
            rotation=Rotation.identity(),
            angular_velocity=np.zeros(3),
            target_position=np.array([0.0, 0.0, 1.5]),
            dt=0.02,
        )
        # Thrust should be less than hover thrust (m*g) since drone is above target
        assert result["thrust"] < 1.5 * 9.81

    def test_below_target_increases_thrust(self, module):
        """Position below target → increased thrust."""
        result = module.compute_control(
            position=np.array([0.0, 0.0, 1.0]),  # below target
            velocity=np.zeros(3),
            rotation=Rotation.identity(),
            angular_velocity=np.zeros(3),
            target_position=np.array([0.0, 0.0, 1.5]),
            dt=0.02,
        )
        assert result["thrust"] > 1.5 * 9.81

    def test_error_vectors_correct_sign(self, module):
        """ep = position - target, so above target → positive ep_z."""
        result = module.compute_control(
            position=np.array([1.0, 2.0, 3.0]),
            velocity=np.zeros(3),
            rotation=Rotation.identity(),
            angular_velocity=np.zeros(3),
            target_position=np.array([0.0, 0.0, 1.5]),
            dt=0.02,
        )
        assert result["ep"][0] == pytest.approx(1.0)
        assert result["ep"][1] == pytest.approx(2.0)
        assert result["ep"][2] == pytest.approx(1.5)


# ---------------------------------------------------------------------------
# Anti-windup tests
# ---------------------------------------------------------------------------


class TestAntiWindup:
    def test_integral_clipping(self, module):
        """Integral error should be clipped at ±integral_limit."""
        # Run many steps with constant large error to saturate integrator
        for _ in range(1000):
            module.compute_control(
                position=np.array([10.0, 10.0, 10.0]),
                velocity=np.zeros(3),
                rotation=Rotation.identity(),
                angular_velocity=np.zeros(3),
                target_position=np.zeros(3),
                dt=0.02,
            )
        # Integral should be clamped at limit (default 5.0)
        assert np.all(np.abs(module._integral_error) <= 5.0 + 1e-9)

    def test_reset_clears_integral(self, module):
        """reset() should zero the integral error."""
        module.compute_control(
            position=np.array([5.0, 5.0, 5.0]),
            velocity=np.zeros(3),
            rotation=Rotation.identity(),
            angular_velocity=np.zeros(3),
            target_position=np.zeros(3),
            dt=0.02,
        )
        module.reset()
        assert np.allclose(module._integral_error, np.zeros(3))


# ---------------------------------------------------------------------------
# Phase transition tests
# ---------------------------------------------------------------------------


class TestPhaseTransitions:
    def test_patrol_waypoint_advance(self, module, patrol_waypoints):
        """When drone reaches waypoint, index advances to next."""
        result = module.transition_phase(
            current_phase=OODAPhase.PATROL,
            position=np.array([0.0, 0.0, 1.5]),  # at waypoint 0
            target=patrol_waypoints[0],
            waypoints=patrol_waypoints,
            waypoint_idx=0,
            threshold=0.3,
            sim_time=5.0,
            phase_start_time=0.0,
            investigate_timeout=10.0,
        )
        assert result is not None
        new_phase, new_idx, new_target = result
        assert new_phase == OODAPhase.PATROL
        assert new_idx == 1
        assert np.allclose(new_target, patrol_waypoints[1])

    def test_patrol_no_transition_when_far(self, module, patrol_waypoints):
        """No transition when drone is far from waypoint."""
        result = module.transition_phase(
            current_phase=OODAPhase.PATROL,
            position=np.array([1.0, 0.0, 1.5]),  # 1m from waypoint 0
            target=patrol_waypoints[0],
            waypoints=patrol_waypoints,
            waypoint_idx=0,
            threshold=0.3,
            sim_time=5.0,
            phase_start_time=0.0,
            investigate_timeout=10.0,
        )
        assert result is None

    def test_patrol_wraps_around(self, module, patrol_waypoints):
        """Waypoint index wraps from last to first."""
        result = module.transition_phase(
            current_phase=OODAPhase.PATROL,
            position=patrol_waypoints[3],  # at last waypoint
            target=patrol_waypoints[3],
            waypoints=patrol_waypoints,
            waypoint_idx=3,
            threshold=0.3,
            sim_time=20.0,
            phase_start_time=0.0,
            investigate_timeout=10.0,
        )
        assert result is not None
        _, new_idx, new_target = result
        assert new_idx == 0
        assert np.allclose(new_target, patrol_waypoints[0])

    def test_investigate_timeout_to_return(self, module, patrol_waypoints):
        """INVESTIGATE → RETURN after timeout."""
        result = module.transition_phase(
            current_phase=OODAPhase.INVESTIGATE,
            position=np.array([1.0, 1.5, 1.5]),
            target=np.array([1.0, 1.5, 1.5]),
            waypoints=patrol_waypoints,
            waypoint_idx=0,
            threshold=0.3,
            sim_time=15.0,
            phase_start_time=3.0,  # elapsed = 12s > 10s timeout
            investigate_timeout=10.0,
        )
        assert result is not None
        new_phase, _, _ = result
        assert new_phase == OODAPhase.RETURN

    def test_investigate_no_timeout(self, module, patrol_waypoints):
        """INVESTIGATE stays if timeout not reached."""
        result = module.transition_phase(
            current_phase=OODAPhase.INVESTIGATE,
            position=np.array([1.0, 1.5, 1.5]),
            target=np.array([1.0, 1.5, 1.5]),
            waypoints=patrol_waypoints,
            waypoint_idx=0,
            threshold=0.3,
            sim_time=8.0,
            phase_start_time=3.0,  # elapsed = 5s < 10s timeout
            investigate_timeout=10.0,
        )
        assert result is None

    def test_return_to_patrol_on_arrival(self, module, patrol_waypoints):
        """RETURN → PATROL when drone reaches home."""
        result = module.transition_phase(
            current_phase=OODAPhase.RETURN,
            position=np.array([0.05, 0.05, 1.5]),  # near home
            target=patrol_waypoints[0],
            waypoints=patrol_waypoints,
            waypoint_idx=0,
            threshold=0.3,
            sim_time=30.0,
            phase_start_time=20.0,
            investigate_timeout=10.0,
        )
        assert result is not None
        new_phase, new_idx, _ = result
        assert new_phase == OODAPhase.PATROL
        assert new_idx == 0
