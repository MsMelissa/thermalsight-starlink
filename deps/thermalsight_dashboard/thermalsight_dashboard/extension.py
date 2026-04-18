"""IExt lifecycle for the ThermalSight dashboard extension.

Phase 1 wires the window and the AlertBus subscription only.
KitUpdateBridge (spatial telemetry feed) lands in Phase 3, once
config-path resolution and router integration are in place.

Every subscription acquired in on_startup is released in on_shutdown so
hot-reloading the extension in the Windows GUI does not leak callbacks
against destroyed objects.
"""

from __future__ import annotations

import carb
import omni.ext

from .events.alert_bus import AlertBus
from .window import DashboardWindow


class ThermalSightDashboardExtension(omni.ext.IExt):
    def on_startup(self, ext_id: str) -> None:
        carb.log_info(f"[ThermalSight] startup: {ext_id}")
        self._window: DashboardWindow | None = None
        self._update_bridge = None
        self._alert_bus: AlertBus | None = None

        self._window = DashboardWindow()
        self._window.deferred_dock_in("Property")

        self._alert_bus = AlertBus.get_instance()
        self._alert_bus.subscribe(self._window.on_thermal_alert)

    def on_shutdown(self) -> None:
        carb.log_info("[ThermalSight] shutdown")
        if self._alert_bus is not None and self._window is not None:
            self._alert_bus.unsubscribe(self._window.on_thermal_alert)
        self._alert_bus = None
        if self._update_bridge is not None:
            self._update_bridge.shutdown()
            self._update_bridge = None
        if self._window is not None:
            self._window.destroy()
            self._window = None
