"""EventEmitter — line-buffered JSONL writer for Pandora-hybrid dashboard.

Writes ``{event_type, payload}`` events matching NVIDIA's
``omni.kit.livestream.messaging`` wire format (verified against
``C:\\isaacsim\\extscache\\omni.kit.livestream.messaging-1.1.1\\omni\\kit\\
livestream\\messaging\\tests\\test_livestream_messaging.py`` line 75-78).
The FastAPI bridge in ``palantir_integration/event_service.py`` tails
the output file and streams events to the React dashboard over SSE.

Day 12+ migration path: swap the file-append call below for
``omni.kit.app.get_app().get_message_bus_event_stream().push(...)`` —
the payload shape is already OVAS-compatible, so no schema change.

Zero Kit / Isaac Sim dependencies; safe to import in Docker headless
tests and any plain-Python context.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


class EventEmitter:
    """Append-only JSONL writer for the OODA event stream."""

    def __init__(self, log_path: Path):
        self._log_path = Path(log_path)
        self._log_path.parent.mkdir(parents=True, exist_ok=True)

        if self._log_path.exists() and self._log_path.stat().st_size > 0:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            backup = self._log_path.with_name(
                f"{self._log_path.stem}-{stamp}{self._log_path.suffix}"
            )
            self._log_path.rename(backup)

        # buffering=1 = line-buffered text mode; each newline triggers flush
        # so the FastAPI SSE tail sees events without an explicit fsync.
        self._fh = open(self._log_path, "a", buffering=1, encoding="utf-8")
        self._closed = False

    @property
    def log_path(self) -> Path:
        return self._log_path

    def emit(self, event_type: str, payload: dict) -> None:
        if self._closed:
            raise ValueError("EventEmitter is closed")
        line = json.dumps(
            {"event_type": event_type, "payload": payload},
            separators=(",", ":"),
        )
        self._fh.write(line + "\n")
        self._fh.flush()

    def close(self) -> None:
        if self._closed:
            return
        self._fh.close()
        self._closed = True
