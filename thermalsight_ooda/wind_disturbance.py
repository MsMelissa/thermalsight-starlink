"""WindDisturbance — AC unit force field model for PID rejection testing.

Each AC unit is modeled as a PhysX force cone using set_external_force_and_torque().
Force falls off linearly with distance from the AC outlet. Gaussian turbulence
noise is added to the base force vector. The PID controller must reject this
disturbance, providing the "turbulence rejection" experiment metric.
"""

import numpy as np


class ACWindZone:
    """Models a single AC unit's wind force cone."""

    def __init__(self, position, direction, force_n=8.0, radius=3.0):
        pass

    def compute_force(self, drone_position):
        """Compute wind force on drone given its position relative to AC unit."""
        pass


class WindDisturbanceModel:
    """Aggregates wind forces from all AC zones in the data center."""

    def __init__(self):
        pass

    def compute_total_force(self, drone_position):
        """Sum wind forces from all AC zones near the drone."""
        pass
