"""AmbientTempNode — Exterior temperature sensor simulation.

Sinusoidal model for Abilene, TX summer ambient temperature (~95°F base).
When ambient exceeds 100°F (37.8°C), triggers 1.3x cooling multiplier on
the ThermalFieldNode. With base=95°F and amplitude=8°F, extreme heat occurs
roughly 40% of each 120s cycle.

Pure numpy — importable without Isaac Sim for unit testing.
"""

import numpy as np


class AmbientTempNode:
    """Simulates exterior ambient temperature for the data center site.

    Args:
        base_temp_f: Base ambient temperature in Fahrenheit (default 95°F).
        amplitude_f: Sinusoidal amplitude in Fahrenheit (default 8°F).
        period_s: Oscillation period in seconds (default 120s).
    """

    EXTREME_HEAT_THRESHOLD_F = 100.0

    def __init__(
        self,
        base_temp_f: float = 95.0,
        amplitude_f: float = 8.0,
        period_s: float = 120.0,
    ):
        self._base_temp_f = base_temp_f
        self._amplitude_f = amplitude_f
        self._period_s = period_s

    def get_temperature_f(self, sim_time: float) -> float:
        """Return current ambient temperature in Fahrenheit.

        Args:
            sim_time: Simulation time in seconds.

        Returns:
            Ambient temperature in °F.
        """
        return self._base_temp_f + self._amplitude_f * np.sin(
            2.0 * np.pi * sim_time / self._period_s
        )

    def get_temperature_c(self, sim_time: float) -> float:
        """Return current ambient temperature in Celsius.

        Args:
            sim_time: Simulation time in seconds.

        Returns:
            Ambient temperature in °C.
        """
        return (self.get_temperature_f(sim_time) - 32.0) * 5.0 / 9.0

    def is_extreme_heat(self, sim_time: float) -> bool:
        """Check if ambient temperature exceeds the extreme heat threshold (100°F).

        Args:
            sim_time: Simulation time in seconds.

        Returns:
            True if ambient > 100°F.
        """
        return self.get_temperature_f(sim_time) > self.EXTREME_HEAT_THRESHOLD_F
