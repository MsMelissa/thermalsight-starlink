"""ThermalMPCOptimizer — MPC-style cooling action recommender.

Day 5: Analytical proportional fallback. Computes cooling boost proportional
to temperature error above target. Ambient extreme heat applies an additional
1.3x multiplier. Cost function J = (T - T_target)^2 + 0.1 * (boost - 1.0)^2
tracks both thermal deviation and cooling effort.

Day 6: Full scipy.optimize.minimize with prediction horizon, constraints,
and multi-rack coordination via optimize_horizon().

Pure numpy — importable without Isaac Sim for unit testing.
"""

import numpy as np


class ThermalMPCOptimizer:
    """Analytical cooling action recommender with MPC cost function.

    Args:
        target_temp: Desired rack temperature in °C (default 75°C).
        max_cooling_boost: Maximum cooling multiplier (default 2.0x).
    """

    EXTREME_HEAT_THRESHOLD_F = 100.0

    def __init__(self, target_temp: float = 75.0, max_cooling_boost: float = 2.0):
        self._target_temp = target_temp
        self._max_cooling_boost = max_cooling_boost

    def compute_cooling_action(
        self, rack_id: str, current_temp: float, ambient_temp_f: float
    ) -> dict:
        """Compute recommended cooling action for a single rack.

        Analytical fallback: proportional control on temperature error.
        Boost scales linearly with error, clamped to [1.0, max_cooling_boost].
        Ambient extreme heat (>100°F) applies a 1.3x multiplier.

        Args:
            rack_id: Rack identifier (e.g. "rack_11").
            current_temp: Current rack temperature in °C.
            ambient_temp_f: Current ambient exterior temperature in °F.

        Returns:
            dict with keys:
                rack_id: str
                cooling_boost: float (multiplier, 1.0 = no change)
                recommended_action: str (human-readable recommendation)
                cost_value: float (MPC cost J)
        """
        error = current_temp - self._target_temp

        # Proportional boost: 1.0 at target, scales up with error
        if error <= 0:
            boost = 1.0
        else:
            boost = 1.0 + min(error / 30.0, self._max_cooling_boost - 1.0)

        # Ambient extreme heat: 1.3x multiplier
        if ambient_temp_f > self.EXTREME_HEAT_THRESHOLD_F:
            boost *= 1.3

        # Clamp to bounds
        boost = float(np.clip(boost, 1.0, self._max_cooling_boost))

        # MPC cost: thermal deviation + cooling effort penalty
        cost = (current_temp - self._target_temp) ** 2 + 0.1 * (boost - 1.0) ** 2

        # Human-readable recommendation
        if boost <= 1.05:
            action = "nominal — no action needed"
        elif boost <= 1.3:
            action = f"increase cooling by {(boost - 1.0) * 100:.0f}%"
        else:
            action = f"increase cooling by {(boost - 1.0) * 100:.0f}% (aggressive)"

        return {
            "rack_id": rack_id,
            "cooling_boost": round(boost, 3),
            "recommended_action": action,
            "cost_value": round(cost, 2),
        }

    # def optimize_horizon(
    #     self,
    #     rack_id: str,
    #     current_temp: float,
    #     ambient_temp_f: float,
    #     horizon_steps: int = 10,
    #     dt: float = 1.0,
    # ) -> dict:
    #     """Day 6: Full MPC with scipy.optimize.minimize.
    #
    #     Prediction model: OU process forward simulation over horizon.
    #     Decision variable: cooling_boost trajectory [boost_0, ..., boost_N].
    #     Cost: J = sum_{k=0}^{N} (T_k - T_target)^2 + R * (boost_k - 1)^2
    #     Constraints: 1.0 <= boost_k <= max_cooling_boost for all k.
    #
    #     from scipy.optimize import minimize
    #     result = minimize(cost_fn, x0, method='SLSQP', bounds=bounds)
    #     return {"rack_id": rack_id, "cooling_trajectory": result.x, ...}
    #     """
    #     raise NotImplementedError("Full MPC optimization deferred to Day 6")
