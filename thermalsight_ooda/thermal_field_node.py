"""ThermalFieldNode — Stochastic thermal model for 12 data center racks.

Ornstein-Uhlenbeck process per rack: dT = theta * (T_target - T) * dt + sigma * dW
where dW ~ N(0, sqrt(dt)). Deterministic with seed for reproducible demos.

Rack specified by thermal.hot_rack in config simulates cooling failure: T_base
ramps toward 90°C after 30s sim time, crossing the 85°C anomaly threshold ~t=42s.

Pure numpy — importable without Isaac Sim for unit testing.
"""

import numpy as np
import yaml


class ThermalFieldNode:
    """Independent stochastic thermal model for each rack in the data center.

    Args:
        rack_config_path: Path to rack_layout.yaml with rack positions and thermal config.
        seed: RNG seed for deterministic trajectories.
    """

    def __init__(self, rack_config_path: str, seed: int = 42):
        with open(rack_config_path, encoding="utf-8") as f:
            cfg = yaml.safe_load(f)

        thermal_cfg = cfg.get("thermal", {})
        self._anomaly_threshold = thermal_cfg.get("anomaly_threshold_c", 85.0)
        self._warning_threshold = thermal_cfg.get("warning_threshold_c", 80.0)
        self._hot_rack_id = thermal_cfg.get("hot_rack", "rack_11")

        # OU process parameters (from config or defaults)
        self._theta = thermal_cfg.get("ou_theta", 2.0)
        self._sigma = thermal_cfg.get("ou_sigma", 0.8)
        self._hot_ramp_start = thermal_cfg.get("hot_rack_ramp_start_s", 30.0)
        self._hot_ramp_duration = thermal_cfg.get("hot_rack_ramp_duration_s", 15.0)
        self._hot_ramp_target = thermal_cfg.get("hot_rack_target_c", 90.0)

        self._rng = np.random.RandomState(seed)

        # Build per-rack state from config
        self._rack_ids: list[str] = []
        self._rack_positions: dict[str, list[float]] = {}
        self._t_base: dict[str, float] = {}
        self._t_current: dict[str, float] = {}
        self._heat_load_kw: dict[str, float] = {}

        for rack in cfg["racks"]:
            rid = rack["id"]
            self._rack_ids.append(rid)
            self._rack_positions[rid] = rack["position"]

            if rid == self._hot_rack_id:
                self._t_base[rid] = 40.0
                self._t_current[rid] = 40.0
                self._heat_load_kw[rid] = 25.0
            else:
                base = float(self._rng.uniform(25.0, 45.0))
                self._t_base[rid] = base
                self._t_current[rid] = base
                self._heat_load_kw[rid] = float(self._rng.uniform(15.0, 25.0))

        # Active cooling boosts (set by MPC optimizer, cleared each step)
        self._cooling_boosts: dict[str, float] = {}

    def apply_cooling_boost(self, rack_id: str, boost: float):
        """Apply a temporary cooling boost multiplier to a rack's theta.

        Called by the MPC optimizer when a cooling action is recommended.
        The boost persists until cleared by clear_cooling_boosts().

        Args:
            rack_id: Rack to boost cooling for.
            boost: Multiplier on theta (e.g. 1.5 = 50% more cooling).
        """
        self._cooling_boosts[rack_id] = boost

    def clear_cooling_boosts(self):
        """Clear all active cooling boosts."""
        self._cooling_boosts.clear()

    @property
    def rack_ids(self) -> list[str]:
        """Return ordered list of rack IDs."""
        return list(self._rack_ids)

    @property
    def temperatures(self) -> dict[str, float]:
        """Return current temperatures (read-only snapshot)."""
        return dict(self._t_current)

    def step(
        self, dt: float, sim_time: float, ambient_extreme: bool = False
    ) -> dict[str, float]:
        """Advance all rack thermal models by one timestep.

        Args:
            dt: Time delta in seconds (typically 1.0 for 1Hz thermal updates).
            sim_time: Current simulation time in seconds.
            ambient_extreme: If True, apply 1.3x theta (more aggressive cooling).

        Returns:
            dict mapping rack_id to current temperature in Celsius.
        """
        for rid in self._rack_ids:
            t_base = self._t_base[rid]
            theta = self._theta

            # Hot rack ramp: after ramp_start, T_base linearly ramps to target
            if rid == self._hot_rack_id and sim_time > self._hot_ramp_start:
                ramp_progress = min(
                    (sim_time - self._hot_ramp_start) / self._hot_ramp_duration, 1.0
                )
                t_base = 40.0 + (self._hot_ramp_target - 40.0) * ramp_progress
                # Reduce mean reversion so the ramp takes hold
                theta = 0.3

            # Heat load offset: +0.5°C per kW above 15kW baseline
            t_target = t_base + (self._heat_load_kw[rid] - 15.0) * 0.5

            # Ambient extreme heat: 1.3x theta = faster cooling reversion
            theta_eff = theta * 1.3 if ambient_extreme else theta

            # MPC cooling boost: multiply theta for targeted racks
            if rid in self._cooling_boosts:
                theta_eff *= self._cooling_boosts[rid]

            # Ornstein-Uhlenbeck exact solution (unconditionally stable at any dt).
            # Euler-Maruyama diverges when theta*dt >= 2; the exact form avoids this.
            decay = np.exp(-theta_eff * dt)
            noise_std = self._sigma * np.sqrt((1.0 - decay**2) / (2.0 * theta_eff))
            self._t_current[rid] = (
                t_target
                + (self._t_current[rid] - t_target) * decay
                + noise_std * self._rng.randn()
            )

            # Physical bounds
            self._t_current[rid] = float(np.clip(self._t_current[rid], 15.0, 120.0))

        return dict(self._t_current)

    def get_anomalies(self) -> list[dict]:
        """Return list of racks exceeding the anomaly threshold.

        Returns:
            List of dicts with keys: rack_id, temperature, position.
        """
        anomalies = []
        for rid in self._rack_ids:
            temp = self._t_current[rid]
            if temp > self._anomaly_threshold:
                anomalies.append(
                    {
                        "rack_id": rid,
                        "temperature": temp,
                        "position": list(self._rack_positions[rid]),
                    }
                )
        return anomalies

    def get_status(self, rack_id: str) -> str:
        """Return thermal status level for a rack.

        Returns:
            "anomaly" if > anomaly_threshold (85°C),
            "warning" if > warning_threshold (80°C),
            "normal" otherwise.
        """
        temp = self._t_current[rack_id]
        if temp > self._anomaly_threshold:
            return "anomaly"
        if temp > self._warning_threshold:
            return "warning"
        return "normal"
