"""ObserveModule — Sensor data aggregation for the OODA loop.

Aggregates raw vehicle state and sensor data into a structured observation
dictionary consumed by OrientModule. Day 3: direct state pass-through.
Future (Day 5+): ROS 2 topic subscriptions for thermal field data.
"""


class ObserveModule:
    """Aggregates raw sensor data into structured observations."""

    def __init__(self):
        self._last_observation = None

    def update(
        self,
        position,
        velocity,
        rotation,
        angular_velocity,
        sensor_data,
        thermal_data=None,
    ):
        """Process vehicle state and sensor readings into structured observation.

        Args:
            position: np.ndarray [x, y, z] in ENU inertial frame.
            velocity: np.ndarray [vx, vy, vz] in ENU inertial frame.
            rotation: scipy.spatial.transform.Rotation (body attitude).
            angular_velocity: np.ndarray [p, q, r] in FLU body frame.
            sensor_data: dict of sensor_type → data from Pegasus callbacks.
            thermal_data: dict[str, float] from ThermalFieldNode (cached at 1Hz).

        Returns:
            dict: Structured observation for OrientModule.
        """
        self._last_observation = {
            "position": position,
            "velocity": velocity,
            "rotation": rotation,
            "angular_velocity": angular_velocity,
            "sensors": sensor_data,
            "thermal_data": thermal_data,
        }
        return self._last_observation

    @property
    def last_observation(self):
        """Most recent observation (for external consumers)."""
        return self._last_observation
