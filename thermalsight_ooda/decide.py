"""DecideModule — PID flight controller and phase state machine.

Wraps the PID + SO(3) attitude control math for testability. The core math
is pure numpy/scipy with no Isaac Sim or Pegasus dependencies, so unit tests
can run without a simulation environment.

Control law (from Pegasus NonlinearController, BSD-3):
    Outer: F_des = -(Kp @ ep) - (Kd @ ev) - (Ki @ ei) + [0, 0, m*g]
    Inner: tau = -(Kr @ e_R) - (Kw @ e_w), e_R via SO(3) vee map
    Rotor: vehicle.force_and_torques_to_velocities(u_1, tau)

Initial PID gains: Kp=[10,10,10], Kd=[8.5,8.5,8.5], Ki=[1.5,1.5,1.5].
Attitude gains: Kr=[3.5,3.5,3.5], Kw=[0.5,0.5,0.5].
"""

import numpy as np


class DecideModule:
    """PID controller with OODA phase state machine."""

    def __init__(
        self,
        Kp=None,
        Kd=None,
        Ki=None,
        Kr=None,
        Kw=None,
        mass=1.50,
        g=9.81,
        integral_limit=5.0,
    ):
        self._Kp = np.diag(Kp or [10.0, 10.0, 15.0])
        self._Kd = np.diag(Kd or [8.5, 8.5, 12.0])
        self._Ki = np.diag(Ki or [1.5, 1.5, 3.0])
        self._Kr = np.diag(Kr or [3.5, 3.5, 3.5])
        self._Kw = np.diag(Kw or [0.5, 0.5, 0.5])
        self._mass = mass
        self._g = g
        self._integral_limit = integral_limit
        self._integral_error = np.zeros(3)

    def reset(self):
        """Reset integrator state."""
        self._integral_error = np.zeros(3)

    def compute_control(
        self, position, velocity, rotation, angular_velocity, target_position, dt
    ):
        """Run PID position controller + SO(3) attitude inner loop.

        All inputs/outputs are numpy arrays — no Pegasus/Isaac dependencies.

        Args:
            position: np.ndarray [x, y, z] ENU.
            velocity: np.ndarray [vx, vy, vz] ENU.
            rotation: scipy Rotation (body attitude).
            angular_velocity: np.ndarray [p, q, r] FLU body frame.
            target_position: np.ndarray [x, y, z] desired position.
            dt: float, physics timestep in seconds.

        Returns:
            dict with keys: thrust (float), torque (np.ndarray 3D),
                  ep, ev, eR, ew (error vectors for logging).
        """
        # --- Outer loop: position PID ---
        ep = position - target_position
        ev = velocity  # v_ref = 0 for Day 3

        self._integral_error += ep * dt
        self._integral_error = np.clip(
            self._integral_error, -self._integral_limit, self._integral_limit
        )

        F_des = (
            -(self._Kp @ ep)
            - (self._Kd @ ev)
            - (self._Ki @ self._integral_error)
            + np.array([0.0, 0.0, self._mass * self._g])
        )

        # --- Inner loop: attitude from desired force ---
        R = rotation.as_matrix()
        Z_B = R[:, 2]

        u_1 = float(F_des @ Z_B)

        F_des_norm = np.linalg.norm(F_des)
        if F_des_norm < 1e-6:
            Z_b_des = np.array([0.0, 0.0, 1.0])
        else:
            Z_b_des = F_des / F_des_norm

        # Desired rotation from Z_b_des + yaw=0
        X_c_des = np.array([1.0, 0.0, 0.0])
        Z_b_cross_X_c = np.cross(Z_b_des, X_c_des)
        cross_norm = np.linalg.norm(Z_b_cross_X_c)
        if cross_norm < 1e-6:
            Y_b_des = np.array([0.0, 1.0, 0.0])
        else:
            Y_b_des = Z_b_cross_X_c / cross_norm

        X_b_des = np.cross(Y_b_des, Z_b_des)
        R_des = np.c_[X_b_des, Y_b_des, Z_b_des]

        e_R = 0.5 * vee((R_des.T @ R) - (R.T @ R_des))
        e_w = angular_velocity  # w_des = 0 for hover/waypoints

        tau = -(self._Kr @ e_R) - (self._Kw @ e_w)

        return {
            "thrust": u_1,
            "torque": tau,
            "ep": ep,
            "ev": ev,
            "eR": e_R,
            "ew": e_w,
        }

    def transition_phase(
        self,
        current_phase,
        position,
        target,
        waypoints,
        waypoint_idx,
        threshold,
        sim_time,
        phase_start_time,
        investigate_timeout,
    ):
        """Evaluate phase transitions. Returns (new_phase, new_waypoint_idx, new_target) or None.

        Pure logic — no side effects. The caller (OODABackend) applies the result.
        """
        from thermalsight_ooda.ooda_backend import OODAPhase

        if current_phase == OODAPhase.PATROL:
            dist = np.linalg.norm(position - target)
            if dist < threshold:
                new_idx = (waypoint_idx + 1) % len(waypoints)
                return OODAPhase.PATROL, new_idx, waypoints[new_idx].copy()
            return None

        elif current_phase == OODAPhase.INVESTIGATE:
            if (sim_time - phase_start_time) > investigate_timeout:
                return OODAPhase.RETURN, 0, waypoints[0].copy()
            return None

        elif current_phase == OODAPhase.RETURN:
            dist = np.linalg.norm(position - waypoints[0])
            if dist < threshold:
                return OODAPhase.PATROL, 0, waypoints[0].copy()
            return None

        return None


def vee(S):
    """Vee map: so(3) → R^3. Extracts vector from skew-symmetric matrix."""
    return np.array([-S[1, 2], S[0, 2], -S[0, 1]])
