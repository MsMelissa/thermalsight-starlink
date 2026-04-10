"""OrientModule — State filtering and context fusion for the OODA loop.

Fuses drone state observation with phase context and thermal anomaly detection.
check_thermal_alert() returns the hottest rack exceeding the 85°C anomaly
threshold, or None if all racks are within normal operating range.
"""


class OrientModule:
    """Filters observations and fuses context for decision-making."""

    def __init__(self):
        self._thermal_alert = None

    def update(self, observation, phase, target_position):
        """Process observation, inject phase context, return oriented state.

        Args:
            observation: dict from ObserveModule.update().
            phase: Current OODAPhase enum value.
            target_position: np.ndarray current target waypoint.

        Returns:
            dict: Oriented state for DecideModule.
        """
        thermal_alert = self.check_thermal_alert(observation.get("thermal_data"))
        return {
            **observation,
            "phase": phase,
            "target_position": target_position,
            "thermal_alert": thermal_alert,
        }

    def check_thermal_alert(self, thermal_data=None):
        """Check if any rack exceeds the 85°C anomaly threshold.

        Args:
            thermal_data: dict[str, float] from ThermalFieldNode.step().

        Returns:
            dict with rack_id and temperature for the hottest anomaly, or None.
        """
        if thermal_data is None:
            return None
        hottest_id = None
        hottest_temp = 0.0
        for rack_id, temp in thermal_data.items():
            if temp > 85.0 and temp > hottest_temp:
                hottest_id = rack_id
                hottest_temp = temp
        if hottest_id is None:
            return None
        self._thermal_alert = {"rack_id": hottest_id, "temperature": hottest_temp}
        return self._thermal_alert
