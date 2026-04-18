"""In-process pub/sub for ThermalAlert.

The dashboard subscribes on startup; the OODA stack publishes from
decide.py on INVESTIGATE anomaly confirmation. Single-process by design;
a Day 12 Palantir Foundry adapter replaces this sink without touching
the publisher side.

Subscriber exceptions are swallowed and logged — a buggy UI handler
must not take down the OODA controller.
"""

from __future__ import annotations

from typing import Callable

import carb

from thermalsight_ooda.alerts import ThermalAlert


class AlertBus:
    _instance: "AlertBus | None" = None

    @classmethod
    def get_instance(cls) -> "AlertBus":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self) -> None:
        self._subscribers: list[Callable[[ThermalAlert], None]] = []

    def subscribe(self, cb: Callable[[ThermalAlert], None]) -> None:
        if cb not in self._subscribers:
            self._subscribers.append(cb)

    def unsubscribe(self, cb: Callable[[ThermalAlert], None]) -> None:
        if cb in self._subscribers:
            self._subscribers.remove(cb)

    def publish(self, alert: ThermalAlert) -> None:
        for cb in list(self._subscribers):
            try:
                cb(alert)
            except Exception as exc:
                carb.log_error(f"[AlertBus] subscriber raised: {exc!r}")
