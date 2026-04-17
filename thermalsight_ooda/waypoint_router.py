"""WaypointRouter — aisle-aware motion planning for cross-aisle drone paths.

Decomposes cross-aisle paths into safe waypoint sequences via transit nodes
at row ends. Ensures every waypoint maintains >= 0.49m clearance from all
rack collision AABBs.

The PID controller is a straight-line point-to-point controller with no
obstacle awareness. This router sits between the OODA phase state machine
and the PID, ensuring the PID never receives a target that requires
crossing a rack row in a straight line.

Pure numpy — importable without Isaac Sim for unit testing.
"""

from __future__ import annotations

import numpy as np
import yaml

PATROL_Z = 1.5
TRANSIT_Y_SOUTH = -1.8
TRANSIT_Y_NORTH = 1.8
MIN_CLEARANCE_M = 0.49  # 0.49 not 0.50 — aisle center is exactly 0.5m from rack face


class RackAABB:
    """Axis-aligned bounding box for a single rack."""

    __slots__ = ("x_min", "x_max", "y_min", "y_max", "z_min", "z_max")

    def __init__(
        self,
        center_x: float,
        center_y: float,
        depth: float,
        width: float,
        height: float,
    ):
        self.x_min = center_x - depth / 2
        self.x_max = center_x + depth / 2
        self.y_min = center_y - width / 2
        self.y_max = center_y + width / 2
        self.z_min = 0.0
        self.z_max = height

    def clearance(self, point: np.ndarray) -> float:
        """Minimum distance from point to the AABB surface.

        Returns positive if outside, negative if inside.
        """
        dx = max(self.x_min - point[0], 0.0, point[0] - self.x_max)
        dy = max(self.y_min - point[1], 0.0, point[1] - self.y_max)
        dz = max(self.z_min - point[2], 0.0, point[2] - self.z_max)
        dist = np.sqrt(dx**2 + dy**2 + dz**2)
        if dist > 0:
            return float(dist)
        # Inside the box — return negative of shallowest penetration
        pen_x = min(abs(point[0] - self.x_min), abs(point[0] - self.x_max))
        pen_y = min(abs(point[1] - self.y_min), abs(point[1] - self.y_max))
        pen_z = min(abs(point[2] - self.z_min), abs(point[2] - self.z_max))
        return -min(pen_x, pen_y, pen_z)

    def segment_intersects(self, p0: np.ndarray, p1: np.ndarray) -> bool:
        """Test if line segment p0→p1 intersects this AABB (slab method)."""
        d = p1 - p0
        tmin = 0.0
        tmax = 1.0
        for i, (lo, hi) in enumerate(
            [
                (self.x_min, self.x_max),
                (self.y_min, self.y_max),
                (self.z_min, self.z_max),
            ]
        ):
            if abs(d[i]) < 1e-12:
                if p0[i] < lo or p0[i] > hi:
                    return False
            else:
                t1 = (lo - p0[i]) / d[i]
                t2 = (hi - p0[i]) / d[i]
                if t1 > t2:
                    t1, t2 = t2, t1
                tmin = max(tmin, t1)
                tmax = min(tmax, t2)
                if tmin > tmax:
                    return False
        return True


class WaypointRouter:
    """Plans safe multi-segment paths between aisle positions.

    Maintains a fixed graph of four transit nodes at row ends. All cross-aisle
    motion routes through these nodes at Y=±1.8 (past rack Y extent ±1.28).

    Args:
        config_path: Path to rack_layout.yaml. None for test defaults.
    """

    def __init__(self, config_path: str | None = None):
        if config_path is not None:
            with open(config_path, encoding="utf-8") as f:
                cfg = yaml.safe_load(f)
            dims = cfg["rack_dimensions"]
            aisles = cfg["aisles"]
            self._aisle_1_x = float(aisles["aisle_1_center_x"])
            self._aisle_2_x = float(aisles["aisle_2_center_x"])
            rack_depth = float(dims["depth_m"])
            rack_width = float(dims["width_m"])
            rack_height = float(dims["height_m"])
            self._rack_aabbs: list[RackAABB] = []
            for rack in cfg["racks"]:
                pos = rack["position"]
                self._rack_aabbs.append(
                    RackAABB(pos[0], pos[1], rack_depth, rack_width, rack_height)
                )
        else:
            # Test defaults matching Day 6 probe geometry
            self._aisle_1_x = 1.2108
            self._aisle_2_x = 3.6324
            rack_depth = 1.4216
            rack_width = 0.6035
            rack_height = 3.1663
            self._rack_aabbs = []

        # Aisle X boundaries (rack face edges)
        half_depth = rack_depth / 2
        row_b_x = (self._aisle_1_x + self._aisle_2_x) / 2  # Row B center
        self._aisle_1_x_max = row_b_x - half_depth  # Row B front edge
        self._aisle_1_x_min = self._aisle_1_x - (self._aisle_1_x_max - self._aisle_1_x)
        self._aisle_2_x_min = row_b_x + half_depth  # Row B back edge
        self._aisle_2_x_max = self._aisle_2_x + (self._aisle_2_x - self._aisle_2_x_min)

        # Transit nodes
        self.A1_S = np.array([self._aisle_1_x, TRANSIT_Y_SOUTH, PATROL_Z])
        self.A1_N = np.array([self._aisle_1_x, TRANSIT_Y_NORTH, PATROL_Z])
        self.A2_S = np.array([self._aisle_2_x, TRANSIT_Y_SOUTH, PATROL_Z])
        self.A2_N = np.array([self._aisle_2_x, TRANSIT_Y_NORTH, PATROL_Z])

    @property
    def aisle_1_x(self) -> float:
        return self._aisle_1_x

    @property
    def aisle_2_x(self) -> float:
        return self._aisle_2_x

    def current_aisle(self, position: np.ndarray) -> int | None:
        """Determine which aisle a position is in.

        Returns 1, 2, or None (transit zone / outside aisles).
        """
        x = position[0]
        if self._aisle_1_x_min <= x <= self._aisle_1_x_max:
            return 1
        if self._aisle_2_x_min <= x <= self._aisle_2_x_max:
            return 2
        return None

    def route(
        self,
        from_pos: np.ndarray,
        to_pos: np.ndarray,
        to_aisle: int | None = None,
    ) -> list[np.ndarray]:
        """Generate a safe waypoint sequence from from_pos to to_pos.

        Same aisle → [to_pos].
        Cross-aisle → [exit_node, enter_node, to_pos] via nearest Y end.
        From transit zone → [enter_node, to_pos].

        Returns list of waypoints (not including from_pos).
        Raises ValueError if any waypoint fails clearance check.
        Raises AssertionError if drone is in transit zone at unsafe Y.
        """
        from_aisle = self.current_aisle(from_pos)
        if to_aisle is None:
            to_aisle = self.current_aisle(to_pos)

        # Same aisle — direct path is safe
        if from_aisle == to_aisle and from_aisle is not None:
            waypoints = [to_pos.copy()]
            self._assert_clearance(waypoints)
            return waypoints

        # Transit zone safety check
        if from_aisle is None:
            assert abs(from_pos[1]) >= TRANSIT_Y_SOUTH * -1 - 0.1, (
                f"Drone in transit zone at unsafe Y={from_pos[1]:.2f} "
                f"(must be |Y| >= {abs(TRANSIT_Y_SOUTH)})"
            )

        # Pick nearest transit Y based on drone's current Y
        use_south = from_pos[1] < 0

        waypoints: list[np.ndarray] = []

        if from_aisle is not None:
            # Step 1: fly to aisle center at row-end before crossing.
            # Always included — stabilizes the drone at aisle center X and
            # transit Y before the cross-aisle segment. If already there,
            # the PID has near-zero error and pops immediately.
            exit_x = self._aisle_1_x if from_aisle == 1 else self._aisle_2_x
            exit_y = TRANSIT_Y_SOUTH if use_south else TRANSIT_Y_NORTH
            exit_node = np.array([exit_x, exit_y, PATROL_Z])
            waypoints.append(exit_node)

        # Step 2: cross to target aisle at transit Y
        enter_x = self._aisle_1_x if to_aisle == 1 else self._aisle_2_x
        enter_y = TRANSIT_Y_SOUTH if use_south else TRANSIT_Y_NORTH
        enter_node = np.array([enter_x, enter_y, PATROL_Z])
        waypoints.append(enter_node)

        # Step 3: destination
        waypoints.append(to_pos.copy())

        self._assert_clearance(waypoints)
        return waypoints

    def nearest_same_aisle_waypoint(
        self, position: np.ndarray, waypoints: list[np.ndarray]
    ) -> tuple[int, np.ndarray]:
        """Find nearest patrol waypoint in the same aisle as position.

        Falls back to absolute nearest if no same-aisle match.
        """
        pos_aisle = self.current_aisle(position)
        best_idx = 0
        best_dist = float("inf")
        # First pass: same-aisle only
        for i, wp in enumerate(waypoints):
            if self.current_aisle(wp) == pos_aisle or pos_aisle is None:
                dist = float(np.linalg.norm(position - wp))
                if dist < best_dist:
                    best_dist = dist
                    best_idx = i
        # If nothing found (shouldn't happen), fall back to absolute nearest
        if best_dist == float("inf"):
            for i, wp in enumerate(waypoints):
                dist = float(np.linalg.norm(position - wp))
                if dist < best_dist:
                    best_dist = dist
                    best_idx = i
        return best_idx, waypoints[best_idx].copy()

    def segment_clear_of_racks(self, p0: np.ndarray, p1: np.ndarray) -> bool:
        """Return True if the straight-line segment p0→p1 does not intersect
        any rack AABB."""
        for aabb in self._rack_aabbs:
            if aabb.segment_intersects(p0, p1):
                return False
        return True

    def _assert_clearance(self, waypoints: list[np.ndarray]) -> None:
        """Assert every waypoint is >= MIN_CLEARANCE_M from all rack AABBs."""
        for i, wp in enumerate(waypoints):
            for aabb in self._rack_aabbs:
                clearance = aabb.clearance(wp)
                if clearance < MIN_CLEARANCE_M:
                    raise ValueError(
                        f"Waypoint {i} at ({wp[0]:.4f}, {wp[1]:.4f}, {wp[2]:.4f}) "
                        f"has only {clearance:.3f}m clearance "
                        f"(min {MIN_CLEARANCE_M}m)"
                    )
