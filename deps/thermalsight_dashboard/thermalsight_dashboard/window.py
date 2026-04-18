"""DashboardWindow — root omni.ui.Window for the operator dashboard.

Phase 1 ships an empty docked window that proves the frame composes and
hot-reload cleanup works end to end. Panels land in Phase 2; live event
handlers land in Phase 3.
"""

from __future__ import annotations

import carb
import omni.ui as ui


class DashboardWindow:
    WINDOW_TITLE = "ThermalSight — Operator Dashboard"

    def __init__(self) -> None:
        self._window: ui.Window | None = ui.Window(
            self.WINDOW_TITLE,
            width=420,
            height=720,
            flags=ui.WINDOW_FLAGS_NO_SCROLLBAR,
        )
        with self._window.frame:
            self._build_ui()

    def _build_ui(self) -> None:
        with ui.VStack(spacing=8):
            ui.Spacer(height=4)
            ui.Label(self.WINDOW_TITLE)
            ui.Label("(Phase 1 scaffold — panels land in Phase 2.)")

    def deferred_dock_in(self, target: str) -> None:
        if self._window is None:
            return
        self._window.deferred_dock_in(target, ui.DockPolicy.DO_NOTHING)

    def on_drone_position(self, pos: tuple[float, float, float], zone: str) -> None:
        pass

    def on_thermal_alert(self, alert) -> None:
        carb.log_info(f"[ThermalSight] alert received: {alert}")

    def destroy(self) -> None:
        if self._window is not None:
            self._window.destroy()
            self._window = None
