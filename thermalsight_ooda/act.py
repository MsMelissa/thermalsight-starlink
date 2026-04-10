"""ActModule — Motor command execution and alert dispatch.

Converts DecideModule's thrust + torque output into rotor angular velocities
via the Pegasus vehicle's allocation matrix. Alert dispatch logs thermal
anomalies (Day 6: Palantir Foundry integration).
"""


class ActModule:
    """Executes control commands and dispatches enterprise alerts."""

    def apply_control(self, thrust, torque, vehicle):
        """Convert thrust + torque to rotor angular velocities.

        Args:
            thrust: float, total thrust along body Z in Newtons.
            torque: np.ndarray, 3D torque vector in body frame [Nm].
            vehicle: Pegasus Multirotor with force_and_torques_to_velocities().

        Returns:
            list: Rotor angular velocities [rad/s] for each motor.
        """
        if vehicle is not None:
            return vehicle.force_and_torques_to_velocities(thrust, torque)
        return [0.0, 0.0, 0.0, 0.0]

    def send_alert(self, alert_payload):
        """Log thermal alert. Day 6: dispatch to Palantir Foundry.

        Args:
            alert_payload: dict with rack_id and temperature, or None.
        """
        if alert_payload:
            print(
                f"[OODA] ALERT: {alert_payload['rack_id']} at "
                f"{alert_payload['temperature']:.1f}°C"
            )
