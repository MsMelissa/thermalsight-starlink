"""WindDisturbance — AC unit force field model for PID rejection testing.

Each AC unit is modeled as a directional force cone. Force falls off linearly
with distance from the AC outlet. Gaussian turbulence noise is added to the
base force vector. The PID controller must reject this disturbance.

Wind force is applied to the drone's rigid body via Pegasus vehicle.apply_force(),
NOT as a PID setpoint offset. This tests the controller's disturbance rejection.
"""

import os

import numpy as np
import yaml


class ACWindZone:
    """Models a single AC unit's directional wind force cone.

    Force = direction * force_N * (1 - dist/radius) + turbulence
    Returns zero outside radius or too close (< 0.1m).
    """

    def __init__(self, position, direction, force_N=6.0, radius=3.0):
        self.position = np.array(position, dtype=np.float64)
        direction = np.array(direction, dtype=np.float64)
        norm = np.linalg.norm(direction)
        self.direction = direction / norm if norm > 1e-9 else np.array([0.0, 0.0, 0.0])
        self.force_N = force_N
        self.radius = radius
        self._turbulence_std = 0.3

    def compute_force(self, drone_position):
        """Compute wind force on drone at given position.

        Args:
            drone_position: np.ndarray shape (3,) — drone ENU position.

        Returns:
            np.ndarray shape (3,) — force vector in world frame (Newtons).
        """
        displacement = np.asarray(drone_position, dtype=np.float64) - self.position
        dist = np.linalg.norm(displacement)

        if dist >= self.radius or dist < 0.1:
            return np.zeros(3)

        # Linear falloff: full force at AC, zero at radius edge
        falloff = 1.0 - (dist / self.radius)

        # Base directional force + stochastic turbulence
        base_force = self.direction * self.force_N * falloff
        turbulence = np.random.normal(0, self._turbulence_std, 3)

        return base_force + turbulence


class WindDisturbanceManager:
    """Aggregates wind forces from all AC zones in the data center.

    Loads AC unit configs from rack_layout.yaml and instantiates ACWindZone
    for each. Computes net wind force at any position.
    """

    def __init__(self, config_path=None):
        self.zones = []

        if config_path is None:
            config_path = "/workspace/starlink/config/rack_layout.yaml"

        if os.path.isfile(config_path):
            with open(config_path, encoding="utf-8") as f:
                layout = yaml.safe_load(f)

            for ac_cfg in layout.get("ac_units", []):
                zone = ACWindZone(
                    position=ac_cfg["position"],
                    direction=ac_cfg["direction"],
                    force_N=ac_cfg.get("force_N", 6.0),
                    radius=ac_cfg.get("radius", 3.0),
                )
                self.zones.append(zone)
                print(
                    f"[Wind] AC zone '{ac_cfg['id']}' at {ac_cfg['position']}, "
                    f"F={ac_cfg.get('force_N', 6.0)}N, R={ac_cfg.get('radius', 3.0)}m"
                )
        else:
            print(f"[Wind] Config not found at {config_path}, no wind zones loaded")

    def compute_net_force(self, drone_position):
        """Sum wind forces from all AC zones at the drone's current position.

        Args:
            drone_position: np.ndarray shape (3,) — drone ENU position.

        Returns:
            np.ndarray shape (3,) — net wind force vector (Newtons).
        """
        total = np.zeros(3)
        for zone in self.zones:
            total += zone.compute_force(drone_position)
        return total
