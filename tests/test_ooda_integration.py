"""Integration tests for OODA phase state machine with thermal anomaly triggers.

Tests the full PATROL → INVESTIGATE → RETURN → PATROL cycle using the real
OODABackend with mocked vehicle state. No Isaac Sim or Pegasus required —
the Backend stub from ooda_backend.py handles missing Pegasus gracefully.

Usage: python -m pytest tests/test_ooda_integration.py -v
"""

import numpy as np

from thermalsight_ooda.ooda_backend import OODABackend, OODAPhase
from thermalsight_ooda.waypoint_router import WaypointRouter


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

PATROL_WAYPOINTS = [
    np.array([1.2108, -1.8, 1.5]),  # WP0 — aisle 1 south
    np.array([1.2108, 1.8, 1.5]),  # WP1 — aisle 1 north
    np.array([3.6324, 1.8, 1.5]),  # WP2 — aisle 2 north
    np.array([3.6324, -1.8, 1.5]),  # WP3 — aisle 2 south
]

INVESTIGATE_POSITIONS = {
    "rack_11": [3.6324, 0.3268, 1.5],  # aisle 2
    "rack_01": [1.2108, -0.9803, 1.5],  # aisle 1
}

INVESTIGATE_AISLES = {
    "rack_11": 2,
    "rack_01": 1,
}

HOME = PATROL_WAYPOINTS[0]  # aisle 1 south
AISLE2 = PATROL_WAYPOINTS[2]  # aisle 2 north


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
    """Create a configured OODABackend with WaypointRouter (test defaults)."""
    backend = OODABackend(vehicle_id=0)
    backend._patrol_waypoints = [wp.copy() for wp in PATROL_WAYPOINTS]
    backend._target_position = PATROL_WAYPOINTS[0].copy()
    backend.set_investigate_positions(INVESTIGATE_POSITIONS)
    backend.set_investigate_aisles(INVESTIGATE_AISLES)
    router = WaypointRouter()  # test defaults, no rack AABBs
    backend.set_router(router)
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

    # Start patrolling in aisle 2 — no thermal data, should stay PATROL
    advance(backend, AISLE2, seconds=1.0)
    assert backend.phase == OODAPhase.PATROL

    # Push thermal data with rack_11 above 85°C
    backend.set_thermal_data({"rack_11": 90.0, "rack_01": 40.0})

    # Drone in aisle 2, rack_11 in aisle 2 → direct route (1 waypoint)
    tick(backend, AISLE2)
    assert backend.phase == OODAPhase.INVESTIGATE


def test_cross_aisle_investigate_routes_through_transit():
    """INVESTIGATE from wrong aisle routes via transit nodes, not diagonal."""
    backend = make_backend()
    target = np.array(INVESTIGATE_POSITIONS["rack_11"])

    # Drone in aisle 1 (HOME), trigger rack_11 (aisle 2)
    advance(backend, HOME, seconds=1.0)
    backend.set_thermal_data({"rack_11": 90.0})
    tick(backend, HOME)
    assert backend.phase == OODAPhase.INVESTIGATE

    # The first target should NOT be the investigate position (cross-aisle).
    # It should be a transit node at Y=-1.8 (south, since HOME Y=-1.8 < 0).
    first_target = backend._target_position
    assert not np.allclose(first_target, target), (
        "Cross-aisle should NOT go direct to target"
    )
    # First target should be at aisle_2_x, transit Y (enter aisle 2 at south end)
    assert first_target[0] == np.float64(3.6324) or abs(first_target[1]) >= 1.7


def test_investigate_to_return():
    """INVESTIGATE transitions to RETURN after dwell time (3s) at target."""
    backend = make_backend()
    target = np.array(INVESTIGATE_POSITIONS["rack_11"])

    # Trigger INVESTIGATE (drone in aisle 2, same aisle → direct route)
    advance(backend, AISLE2, seconds=1.0)
    backend.set_thermal_data({"rack_11": 90.0})
    tick(backend, AISLE2)
    assert backend.phase == OODAPhase.INVESTIGATE

    # Arrive at target but haven't dwelled 3s yet — should stay INVESTIGATE
    advance(backend, target, seconds=2.0)
    assert backend.phase == OODAPhase.INVESTIGATE

    # Dwell past 3s — should transition to RETURN
    advance(backend, target, seconds=2.0)
    assert backend.phase == OODAPhase.RETURN


def test_dwell_timer_excludes_transit():
    """Transit time does not count toward the 3s dwell requirement."""
    backend = make_backend()
    target = np.array(INVESTIGATE_POSITIONS["rack_11"])

    # Trigger from aisle 1 → cross-aisle route: [exit, enter, target]
    advance(backend, HOME, seconds=1.0)
    backend.set_thermal_data({"rack_11": 90.0})
    tick(backend, HOME)
    assert backend.phase == OODAPhase.INVESTIGATE

    # Route is 3 waypoints. Drain transit waypoints by arriving at each.
    # WP1: exit node at (1.2108, -1.8) — drone is already near HOME
    exit_node = backend._target_position.copy()
    advance(backend, exit_node, seconds=1.0)
    assert backend.phase == OODAPhase.INVESTIGATE

    # WP2: enter node at (3.6324, -1.8)
    enter_node = backend._target_position.copy()
    advance(backend, enter_node, seconds=2.0)
    assert backend.phase == OODAPhase.INVESTIGATE

    # Now at the actual investigate target — queue should be empty
    assert len(backend._waypoint_queue) == 0

    # Arrive at target — dwell timer starts now (transit time excluded)
    advance(backend, target, seconds=2.0)
    # Only 2s of dwell — not yet 3s
    assert backend.phase == OODAPhase.INVESTIGATE

    # 2 more seconds at target → dwell complete
    advance(backend, target, seconds=2.0)
    assert backend.phase == OODAPhase.RETURN


def test_investigate_timeout():
    """INVESTIGATE transitions to RETURN after 15s timeout even if target not reached."""
    backend = make_backend()
    far_away = np.array([100.0, 100.0, 100.0])

    # Trigger INVESTIGATE (drone in aisle 2)
    advance(backend, AISLE2, seconds=1.0)
    backend.set_thermal_data({"rack_11": 90.0})
    tick(backend, AISLE2)
    assert backend.phase == OODAPhase.INVESTIGATE

    # Stay far from target for 16 seconds — timeout should trigger RETURN
    advance(backend, far_away, seconds=16.0)
    assert backend.phase == OODAPhase.RETURN


def test_return_to_patrol():
    """RETURN transitions to PATROL when drone reaches nearest waypoint."""
    backend = make_backend()
    target = np.array(INVESTIGATE_POSITIONS["rack_11"])

    # PATROL → INVESTIGATE → RETURN (drone in aisle 2)
    advance(backend, AISLE2, seconds=1.0)
    backend.set_thermal_data({"rack_11": 90.0})
    tick(backend, AISLE2)
    assert backend.phase == OODAPhase.INVESTIGATE

    advance(backend, target, seconds=4.0)
    assert backend.phase == OODAPhase.RETURN

    # RETURN targets nearest same-aisle waypoint
    nearest_wp = backend._target_position.copy()

    # Fly to a position far from nearest waypoint — should stay RETURN
    mid = (nearest_wp + target) / 2
    advance(backend, mid, seconds=1.0)
    assert backend.phase == OODAPhase.RETURN

    # Arrive at nearest waypoint → PATROL
    advance(backend, nearest_wp, seconds=1.0)
    assert backend.phase == OODAPhase.PATROL


def test_no_double_transition():
    """Phase transition cooldown prevents double-triggers within 2s."""
    backend = make_backend()

    # Trigger INVESTIGATE (drone in aisle 2)
    advance(backend, AISLE2, seconds=1.0)
    backend.set_thermal_data({"rack_11": 90.0})
    tick(backend, AISLE2)
    assert backend.phase == OODAPhase.INVESTIGATE

    # Complete INVESTIGATE → RETURN → PATROL quickly
    target = np.array(INVESTIGATE_POSITIONS["rack_11"])
    advance(backend, target, seconds=4.0)
    assert backend.phase == OODAPhase.RETURN

    nearest_wp = backend._target_position.copy()
    advance(backend, nearest_wp, seconds=1.0)
    assert backend.phase == OODAPhase.PATROL

    # Thermal data still shows anomaly — but cooldown should prevent
    # immediate re-trigger for 2s (drone stays in aisle 2)
    tick(backend, AISLE2)
    assert backend.phase == OODAPhase.PATROL, "Should not re-trigger during cooldown"

    # Advance past cooldown (still in aisle 2)
    advance(backend, AISLE2, seconds=3.0)
    assert backend.phase == OODAPhase.INVESTIGATE


def test_integral_reset_on_queue_pop():
    """Integral error is zeroed each time a waypoint is popped from the queue."""
    backend = make_backend()

    # Trigger cross-aisle investigate (from aisle 1 to aisle 2)
    advance(backend, HOME, seconds=1.0)
    backend.set_thermal_data({"rack_11": 90.0})
    tick(backend, HOME)
    assert backend.phase == OODAPhase.INVESTIGATE
    assert len(backend._waypoint_queue) > 0, "Cross-aisle should have queued waypoints"

    # Accumulate large integral error
    backend._integral_error = np.array([10.0, 20.0, 30.0])

    # Arrive at first transit waypoint — pop resets integral to zero,
    # then 1 tick of PID accumulates a small new error
    first_wp = backend._target_position.copy()
    tick(backend, first_wp)

    # Integral should be near-zero (reset + 1 tick of new accumulation)
    assert np.linalg.norm(backend._integral_error) < 1.0, (
        f"Integral should have been reset on pop, got {backend._integral_error}"
    )


def test_full_cycle():
    """Complete PATROL → INVESTIGATE → RETURN → PATROL cycle in sequence."""
    backend = make_backend()
    target = np.array(INVESTIGATE_POSITIONS["rack_11"])

    # Phase 1: PATROL — drone patrols normally (in aisle 2)
    advance(backend, AISLE2, seconds=2.0)
    assert backend.phase == OODAPhase.PATROL

    # Phase 2: Thermal anomaly → INVESTIGATE (same aisle, direct route)
    backend.set_thermal_data({"rack_11": 88.5, "rack_01": 35.0})
    tick(backend, AISLE2)
    assert backend.phase == OODAPhase.INVESTIGATE

    # Phase 3: Arrive at target, dwell 3s → RETURN
    advance(backend, target, seconds=4.0)
    assert backend.phase == OODAPhase.RETURN

    # Phase 4: Fly to return target → PATROL
    return_wp = backend._target_position.copy()
    advance(backend, return_wp, seconds=1.0)
    assert backend.phase == OODAPhase.PATROL
