"""AmbientTemperatureNode — Exterior temperature sensor simulation.

Simulates Abilene, TX summer ambient temperature with sinusoidal cycle (95-110F).
When ambient exceeds 100F, triggers a 1.3x cooling multiplier to all racks.
Publishes to /ambient/temperature.
"""


class AmbientTemperatureNode:
    """ROS 2 node simulating exterior ambient temperature sensor."""

    def __init__(self):
        pass

    def update(self, sim_time):
        """Compute ambient temperature based on sinusoidal cycle."""
        pass

    def publish(self):
        """Publish ambient temperature to /ambient/temperature."""
        pass
