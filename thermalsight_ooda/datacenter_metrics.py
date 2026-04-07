"""DataCenterMetrics — PUE, utilization ramp, and stub thermal model.

Day 4 placeholder: StubThermalField provides sinusoidal temperature cycling
for visual validation of the RackVisualizer color ramp. Replaced by the full
stochastic ThermalFieldNode on Day 5.

DataCenterMetrics computes DSX-aligned facility metrics from per-rack thermal
data: PUE (Power Usage Effectiveness) and GPU utilization ramp-up.
"""

import numpy as np


class StubThermalField:
    """Day 4 placeholder — cycles temperatures for visual validation.

    Each rack oscillates sinusoidally around a random base temperature,
    offset in phase so all 12 racks show different colors at any given time.
    Replaced by full ThermalFieldNode on Day 5.
    """

    def __init__(self, num_racks=12, seed=42):
        self.num_racks = num_racks
        rng = np.random.RandomState(seed)
        self.base_temps = rng.uniform(25, 45, num_racks)

    def get_temperatures(self, sim_time):
        """Return current temperatures for all racks.

        Args:
            sim_time: float — simulation time in seconds.

        Returns:
            dict[str, float] — {rack_id: temp_celsius}.
        """
        temps = {}
        for i in range(self.num_racks):
            temp = self.base_temps[i] + 15.0 * np.sin(
                sim_time * 0.5 + i * 0.5
            )
            temp = float(np.clip(temp, 18.0, 75.0))
            temps[f"rack_{i + 1:02d}"] = temp
        return temps


class DataCenterMetrics:
    """Computes DSX-aligned facility metrics from per-rack thermal data.

    Metrics:
        PUE = Total Facility Power / IT Equipment Power
        Utilization ramp: simulates GPU utilization from 40% to 100% over time
    """

    def __init__(self, num_racks=12, it_power_per_rack_kw=20.0):
        self.num_racks = num_racks
        self.it_power_per_rack_kw = it_power_per_rack_kw

    def compute_pue(self, temperatures, utilization=0.7):
        """Compute Power Usage Effectiveness.

        PUE models cooling overhead scaling with average rack temperature.
        Realistic range: 1.1 (efficient) to 2.0 (poor).

        Args:
            temperatures: dict[str, float] — {rack_id: temp_celsius}.
            utilization: float — GPU utilization fraction [0, 1].

        Returns:
            float — PUE value.
        """
        it_power = self.num_racks * self.it_power_per_rack_kw * utilization
        if it_power <= 0:
            return 999.0

        avg_temp = np.mean(list(temperatures.values()))
        # Cooling overhead increases with temperature
        cooling_factor = 1.0 + max(0, (avg_temp - 25.0)) * 0.008
        total_power = it_power * cooling_factor + 10.0  # 10kW base overhead
        return total_power / it_power

    def compute_utilization_ramp(self, sim_time, ramp_duration=60.0):
        """Simulate GPU utilization ramping from 40% to 100% over time.

        Models the DSX Ramp-Up Simulator concept — gradual workload increase
        as GPU nodes come online.

        Args:
            sim_time: float — simulation time in seconds.
            ramp_duration: float — time to reach full utilization.

        Returns:
            float — utilization fraction [0.4, 1.0].
        """
        progress = min(sim_time / ramp_duration, 1.0)
        return 0.4 + 0.6 * progress
