"""ObserveModule — ROS 2 sensor subscriptions and state aggregation.

Subscribes to drone telemetry topics (/droneN/odom, /droneN/camera/image_raw,
/droneN/lidar/points, /droneN/imu) and aggregates raw sensor data into a
structured observation for the Orient module.
"""


class ObserveModule:
    """Aggregates raw sensor data from ROS 2 topics into structured observations."""

    def __init__(self):
        pass

    def update(self, state, sensor_data):
        """Process new sensor readings and return structured observation."""
        pass
