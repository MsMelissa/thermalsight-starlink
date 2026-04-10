"""Integration tests for OODA phase state machine with thermal anomaly triggers.

Tests the full PATROL → INVESTIGATE → RETURN → PATROL cycle using the real
OODABackend with mocked vehicle state. No Isaac Sim or Pegasus required —
the Backend stub from ooda_backend.py handles missing Pegasus gracefully.

Usage: python -m pytest tests/test_ooda_integration.py -v
"""

import numpy as np

from thermalsight_ooda.ooda_backend import OODABackend, OODAPhase


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

PATROL_WAYPOINTS = [
    np.array([1.035, -1.5, 1.5]),
    np.array([1.035, 1.5, 1.5]),
    np.array([3.105, 1.5, 1.5]),
    np.array([3.105, -1.5, 1.5]),
]

INVESTIGATE_POSITIONS = {
    "rack_11": [3.34, 0.3, 1.5],
    "rack_01": [0.8, -0.9, 1.5],
}

HOME = PATROL_WAYPOINTS[0]


class FakeState:
    """Minimal Pegasus State replacement for testing."""

    def __init__(self, position, velocity=None, attitude=None, angular_velocity=None):
        self.position = np.array(position)
        self.linear_velocity = np.array(velocity if velocity is not None else [0, 0, 0])
        self.attitude = attitude if attitude is not None else [0, 0, 0, 1]
        self.angular_velocity = np.array(
            angular_velocity if angular_velocity is not None else [0, 0, 0]
        )


def make_backend():
    """Create a configured OODABackend without Pegasus vehicle."""
    backend = OODABackend(vehicle_id=0)
    backend._patrol_waypoints = [wp.copy() for wp in PATROL_WAYPOINTS]
    backend._target_position = PATROL_WAYPOINTS[0].copy()
    backend.set_investigate_positions(INVESTIGATE_POSITIONS)
    return backend


def tick(backend, position, dt=0.02):
    """Simulate one physics tick: push state, run OODA update."""
    state = FakeState(position=position)
    backend.update_state(state)
    backend.update(dt)


def advance(backend, position, seconds, dt=0.02):
    """Advance the backend by a given number of seconds at a fixed position."""
    steps = int(seconds / dt)
    for _ in range(steps):
        tick(backend, position, dt)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_patrol_to_investigate():
    """PATROL transitions to INVESTIGATE when thermal anomaly detected."""
    backend = make_backend()

    # Start patrolling — no thermal data, should stay in PATROL
    advance(backend, HOME, seconds=1.0)
    assert backend.phase == OODAPhase.PATROL

    # Push thermal data with rack_11 above 85°C
    backend.set_thermal_data({"rack_11": 90.0, "rack_01": 40.0})

    # Next tick should trigger INVESTIGATE
    tick(backend, HOME)
    assert backend.phase == OODAPhase.INVESTIGATE
    assert np.allclose(backend._target_position, INVESTIGATE_POSITIONS["rack_11"])


def test_investigate_to_return():
    """INVESTIGATE transitions to RETURN after dwell time (3s) at target."""
    backend = make_backend()
    target = np.array(INVESTIGATE_POSITIONS["rack_11"])

    # Trigger INVESTIGATE
    advance(backend, HOME, seconds=1.0)
    backend.set_thermal_data({"rack_11": 90.0})
    tick(backend, HOME)
    assert backend.phase == OODAPhase.INVESTIGATE

    # Arrive at target but haven't dwelled 3s yet — should stay INVESTIGATE
    advance(backend, target, seconds=2.0)
    assert backend.phase == OODAPhase.INVESTIGATE

    # Dwell past 3s — should transition to RETURN
    advance(backend, target, seconds=2.0)
    assert backend.phase == OODAPhase.RETURN


def test_investigate_timeout():
    """INVESTIGATE transitions to RETURN after 15s timeout even if target not reached."""
    backend = make_backend()
    far_away = np.array([100.0, 100.0, 100.0])

    # Trigger INVESTIGATE
    advance(backend, HOME, seconds=1.0)
    backend.set_thermal_data({"rack_11": 90.0})
    tick(backend, HOME)
    assert backend.phase == OODAPhase.INVESTIGATE

    # Stay far from target for 16 seconds — timeout should trigger RETURN
    advance(backend, far_away, seconds=16.0)
    assert backend.phase == OODAPhase.RETURN


def test_return_to_patrol():
    """RETURN transitions to PATROL when drone reaches home position."""
    backend = make_backend()
    target = np.array(INVESTIGATE_POSITIONS["rack_11"])

    # PATROL → INVESTIGATE → RETURN
    advance(backend, HOME, seconds=1.0)
    backend.set_thermal_data({"rack_11": 90.0})
    tick(backend, HOME)
    assert backend.phase == OODAPhase.INVESTIGATE

    advance(backend, target, seconds=4.0)
    assert backend.phase == OODAPhase.RETURN

    # Fly to a position far from home — should stay RETURN
    mid = (HOME + target) / 2
    advance(backend, mid, seconds=1.0)
    assert backend.phase == OODAPhase.RETURN

    # Arrive at home — should transition to PATROL
    advance(backend, HOME, seconds=1.0)
    assert backend.phase == OODAPhase.PATROL


def test_no_double_transition():
    """Phase transition cooldown prevents double-triggers within 2s."""
    backend = make_backend()

    # Trigger INVESTIGATE
    advance(backend, HOME, seconds=1.0)
    backend.set_thermal_data({"rack_11": 90.0})
    tick(backend, HOME)
    assert backend.phase == OODAPhase.INVESTIGATE

    # Complete INVESTIGATE → RETURN → PATROL quickly
    target = np.array(INVESTIGATE_POSITIONS["rack_11"])
    advance(backend, target, seconds=4.0)
    assert backend.phase == OODAPhase.RETURN

    advance(backend, HOME, seconds=1.0)
    assert backend.phase == OODAPhase.PATROL

    # Thermal data still shows anomaly — but cooldown should prevent
    # immediate re-trigger for 2s
    # Tick once — within cooldown window
    tick(backend, HOME)
    assert backend.phase == OODAPhase.PATROL, "Should not re-trigger during cooldown"

    # Advance past cooldown
    advance(backend, HOME, seconds=3.0)
    # Now it should trigger again
    assert backend.phase == OODAPhase.INVESTIGATE


def test_full_cycle():
    """Complete PATROL → INVESTIGATE → RETURN → PATROL cycle in sequence."""
    backend = make_backend()
    target = np.array(INVESTIGATE_POSITIONS["rack_11"])

    # Phase 1: PATROL — drone patrols normally
    advance(backend, HOME, seconds=2.0)
    assert backend.phase == OODAPhase.PATROL

    # Phase 2: Thermal anomaly → INVESTIGATE
    backend.set_thermal_data({"rack_11": 88.5, "rack_01": 35.0})
    tick(backend, HOME)
    assert backend.phase == OODAPhase.INVESTIGATE
    assert np.allclose(backend._target_position, target)

    # Phase 3: Arrive at target, dwell 3s → RETURN
    advance(backend, target, seconds=4.0)
    assert backend.phase == OODAPhase.RETURN
    assert np.allclose(backend._target_position, HOME)

    # Phase 4: Fly home → PATROL
    advance(backend, HOME, seconds=1.0)
    assert backend.phase == OODAPhase.PATROL

    # After RETURN → PATROL at home, the drone immediately reaches waypoint 0
    # and advances to waypoint 1 (normal patrol behavior)
    assert backend._current_waypoint_idx == 1
    assert np.allclose(backend._target_position, PATROL_WAYPOINTS[1])
