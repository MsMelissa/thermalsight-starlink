"""Unit tests for WaypointRouter — aisle-aware motion planning.

Pure numpy tests — no Isaac Sim or Pegasus required.
Usage: python -m pytest tests/test_waypoint_router.py -v
"""

import numpy as np
import pytest

from thermalsight_ooda.waypoint_router import (
    PATROL_Z,
    TRANSIT_Y_NORTH,
    TRANSIT_Y_SOUTH,
    RackAABB,
    WaypointRouter,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

AISLE_1_X = 1.2108
AISLE_2_X = 3.6324

RACK_DEPTH = 1.4216
RACK_WIDTH = 0.6035
RACK_HEIGHT = 3.1663

# Row B boundaries
ROW_B_FRONT = 1.7108  # aisle 1 max X
ROW_B_BACK = 3.1324  # aisle 2 min X


def make_router_with_racks():
    """Create a router loaded with all 12 rack AABBs from known geometry."""
    router = WaypointRouter()
    # Manually add rack AABBs matching the YAML
    y_positions = [-0.9803, -0.3268, 0.3268, 0.9803]
    row_centers = {
        "A": 0.0,
        "B": 2.4216,
        "C": 4.8432,
    }
    for row, cx in row_centers.items():
        for y in y_positions:
            router._rack_aabbs.append(
                RackAABB(cx, y, RACK_DEPTH, RACK_WIDTH, RACK_HEIGHT)
            )
    return router


# ---------------------------------------------------------------------------
# TestRackAABB
# ---------------------------------------------------------------------------


class TestRackAABB:
    def test_clearance_outside(self):
        aabb = RackAABB(0.0, 0.0, 2.0, 1.0, 3.0)
        # Point 1m from +X face (face at x=1.0, point at x=2.0)
        assert aabb.clearance(np.array([2.0, 0.0, 1.5])) == pytest.approx(1.0)

    def test_clearance_inside(self):
        aabb = RackAABB(0.0, 0.0, 2.0, 1.0, 3.0)
        # Point at center — inside
        c = aabb.clearance(np.array([0.0, 0.0, 1.5]))
        assert c < 0

    def test_clearance_on_surface(self):
        aabb = RackAABB(0.0, 0.0, 2.0, 1.0, 3.0)
        # Point exactly on +X face
        assert aabb.clearance(np.array([1.0, 0.0, 1.5])) == pytest.approx(0.0)

    def test_clearance_corner(self):
        aabb = RackAABB(0.0, 0.0, 2.0, 2.0, 2.0)
        # Box: x[-1,1], y[-1,1], z[0,2]. Point (2,2,2) is at corner.
        # dx=1, dy=1, dz=0 → sqrt(2)
        c = aabb.clearance(np.array([2.0, 2.0, 2.0]))
        assert c == pytest.approx(np.sqrt(2.0), abs=0.01)


# ---------------------------------------------------------------------------
# TestCurrentAisle
# ---------------------------------------------------------------------------


class TestCurrentAisle:
    def setup_method(self):
        self.router = WaypointRouter()

    def test_aisle_1_center(self):
        assert self.router.current_aisle(np.array([AISLE_1_X, 0, PATROL_Z])) == 1

    def test_aisle_2_center(self):
        assert self.router.current_aisle(np.array([AISLE_2_X, 0, PATROL_Z])) == 2

    def test_row_b_center_returns_none(self):
        assert self.router.current_aisle(np.array([2.4216, 0, PATROL_Z])) is None

    def test_aisle_1_at_transit_y(self):
        # X in aisle 1 range, Y at transit — still aisle 1
        assert self.router.current_aisle(np.array([AISLE_1_X, 1.8, PATROL_Z])) == 1

    def test_outside_all_aisles(self):
        assert self.router.current_aisle(np.array([-5.0, 0, PATROL_Z])) is None

    def test_aisle_1_near_boundary(self):
        # Just inside aisle 1 boundary (Row B front = 1.7108)
        assert self.router.current_aisle(np.array([1.70, 0, PATROL_Z])) == 1

    def test_aisle_2_near_boundary(self):
        # Just inside aisle 2 boundary (Row B back = 3.1324)
        assert self.router.current_aisle(np.array([3.14, 0, PATROL_Z])) == 2


# ---------------------------------------------------------------------------
# TestSameAisleRoute
# ---------------------------------------------------------------------------


class TestSameAisleRoute:
    def setup_method(self):
        self.router = make_router_with_racks()

    def test_same_aisle_direct(self):
        from_pos = np.array([AISLE_1_X, -1.0, PATROL_Z])
        to_pos = np.array([AISLE_1_X, 0.5, PATROL_Z])
        route = self.router.route(from_pos, to_pos, to_aisle=1)
        assert len(route) == 1
        assert np.allclose(route[0], to_pos)

    def test_same_aisle_2(self):
        from_pos = np.array([AISLE_2_X, 1.0, PATROL_Z])
        to_pos = np.array([AISLE_2_X, -0.5, PATROL_Z])
        route = self.router.route(from_pos, to_pos, to_aisle=2)
        assert len(route) == 1
        assert np.allclose(route[0], to_pos)


# ---------------------------------------------------------------------------
# TestCrossAisleRoute
# ---------------------------------------------------------------------------


class TestCrossAisleRoute:
    def setup_method(self):
        self.router = make_router_with_racks()

    def test_aisle1_to_aisle2_south(self):
        from_pos = np.array([AISLE_1_X, -0.5, PATROL_Z])
        to_pos = np.array([AISLE_2_X, 0.3268, PATROL_Z])
        route = self.router.route(from_pos, to_pos, to_aisle=2)
        # Should have 3 waypoints: exit aisle 1 south, enter aisle 2 south, dest
        assert len(route) == 3
        assert route[0][0] == pytest.approx(AISLE_1_X)
        assert route[0][1] == pytest.approx(TRANSIT_Y_SOUTH)
        assert route[1][0] == pytest.approx(AISLE_2_X)
        assert route[1][1] == pytest.approx(TRANSIT_Y_SOUTH)
        assert np.allclose(route[2], to_pos)

    def test_aisle2_to_aisle1_north(self):
        from_pos = np.array([AISLE_2_X, 0.5, PATROL_Z])
        to_pos = np.array([AISLE_1_X, -0.3, PATROL_Z])
        route = self.router.route(from_pos, to_pos, to_aisle=1)
        assert len(route) == 3
        # North transit (Y > 0)
        assert route[0][1] == pytest.approx(TRANSIT_Y_NORTH)
        assert route[1][1] == pytest.approx(TRANSIT_Y_NORTH)

    def test_already_at_transit_y_includes_exit(self):
        # Drone already at exit node — exit node still included (PID has
        # near-zero error, pops immediately). No skip optimization.
        from_pos = np.array([AISLE_1_X, TRANSIT_Y_SOUTH, PATROL_Z])
        to_pos = np.array([AISLE_2_X, 0.0, PATROL_Z])
        route = self.router.route(from_pos, to_pos, to_aisle=2)
        assert len(route) == 3
        assert route[0][0] == pytest.approx(AISLE_1_X)
        assert route[0][1] == pytest.approx(TRANSIT_Y_SOUTH)
        assert route[1][0] == pytest.approx(AISLE_2_X)
        assert route[1][1] == pytest.approx(TRANSIT_Y_SOUTH)

    def test_all_waypoints_have_z_patrol(self):
        from_pos = np.array([AISLE_1_X, 0.0, PATROL_Z])
        to_pos = np.array([AISLE_2_X, 0.0, PATROL_Z])
        route = self.router.route(from_pos, to_pos, to_aisle=2)
        for wp in route:
            assert wp[2] == pytest.approx(PATROL_Z)


# ---------------------------------------------------------------------------
# TestTransitZone
# ---------------------------------------------------------------------------


class TestTransitZone:
    def setup_method(self):
        self.router = make_router_with_racks()

    def test_from_transit_zone_at_safe_y(self):
        # Drone in Row B X footprint at Y=-1.8 (safe)
        from_pos = np.array([2.4216, TRANSIT_Y_SOUTH, PATROL_Z])
        to_pos = np.array([AISLE_2_X, 0.3, PATROL_Z])
        route = self.router.route(from_pos, to_pos, to_aisle=2)
        # Should route to aisle 2 south transit node, then dest
        assert len(route) == 2
        assert route[0][0] == pytest.approx(AISLE_2_X)

    def test_transit_zone_unsafe_y_raises(self):
        from_pos = np.array([2.4216, 0.5, PATROL_Z])  # Row B center, inside racks
        to_pos = np.array([AISLE_2_X, 0.3, PATROL_Z])
        with pytest.raises(AssertionError, match="unsafe Y"):
            self.router.route(from_pos, to_pos, to_aisle=2)


# ---------------------------------------------------------------------------
# TestClearance
# ---------------------------------------------------------------------------


class TestClearance:
    def setup_method(self):
        self.router = make_router_with_racks()

    def test_aisle_center_waypoints_pass(self):
        # Route within aisle 1 — aisle center is exactly 0.5m from rack face
        from_pos = np.array([AISLE_1_X, -1.5, PATROL_Z])
        to_pos = np.array([AISLE_1_X, 0.5, PATROL_Z])
        route = self.router.route(from_pos, to_pos, to_aisle=1)
        assert len(route) == 1  # No error raised

    def test_cross_aisle_transit_passes(self):
        from_pos = np.array([AISLE_1_X, -0.5, PATROL_Z])
        to_pos = np.array([AISLE_2_X, 0.3268, PATROL_Z])
        # Should not raise — transit nodes at Y=±1.8 are clear of all racks
        route = self.router.route(from_pos, to_pos, to_aisle=2)
        assert len(route) >= 2

    def test_point_inside_rack_raises(self):
        # Route to a point inside rack_05 (Row B, center 2.4216, -0.9803)
        from_pos = np.array([AISLE_1_X, -0.5, PATROL_Z])
        to_pos = np.array([2.4216, -0.9803, PATROL_Z])  # rack_05 center
        with pytest.raises(ValueError, match="clearance"):
            self.router.route(from_pos, to_pos, to_aisle=1)


# ---------------------------------------------------------------------------
# TestNearestSameAisle
# ---------------------------------------------------------------------------

PATROL_WPS = [
    np.array([AISLE_1_X, -1.8, PATROL_Z]),
    np.array([AISLE_1_X, 1.8, PATROL_Z]),
    np.array([AISLE_2_X, 1.8, PATROL_Z]),
    np.array([AISLE_2_X, -1.8, PATROL_Z]),
]


class TestNearestSameAisle:
    def setup_method(self):
        self.router = WaypointRouter()

    def test_in_aisle_1_finds_aisle_1_wp(self):
        pos = np.array([AISLE_1_X, 0.5, PATROL_Z])
        idx, wp = self.router.nearest_same_aisle_waypoint(pos, PATROL_WPS)
        assert idx in (0, 1)  # WP0 or WP1 (both in aisle 1)
        assert self.router.current_aisle(wp) == 1

    def test_in_aisle_2_finds_aisle_2_wp(self):
        pos = np.array([AISLE_2_X, -0.5, PATROL_Z])
        idx, wp = self.router.nearest_same_aisle_waypoint(pos, PATROL_WPS)
        assert idx in (2, 3)  # WP2 or WP3 (both in aisle 2)
        assert self.router.current_aisle(wp) == 2

    def test_nearest_by_distance(self):
        pos = np.array([AISLE_2_X, -1.5, PATROL_Z])
        idx, wp = self.router.nearest_same_aisle_waypoint(pos, PATROL_WPS)
        assert idx == 3  # WP3 at (3.6324, -1.8) is closest
