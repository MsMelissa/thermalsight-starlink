"""FastAPI SSE bridge — tails ``results/events.jsonl`` and streams to Chrome.

Transport-only shim for the Day 7 v3 Pandora-hybrid dashboard. The React
frontend at ``webapp/`` subscribes to ``/events/stream`` and renders six
panels. Payload shape is ``{event_type, payload}`` matching
``omni.kit.livestream.messaging`` so the Day 12+ migration to full
Omniverse Kit App Streaming (OVAS) is a transport swap with zero schema
change — see ``docs/day7-dashboard-specs-v3.md`` §2 and §8.

Default log path assumes the standard dual-runtime layout:
``C:\\starlink_win\\results\\events.jsonl`` on Windows (written by
``scripts/starlink_windows.py``) and ``/mnt/c/starlink_win/results/
events.jsonl`` when the service runs in WSL. Override via the
``STARLINK_EVENTS_LOG`` env var.

Run (WSL):
    uvicorn palantir_integration.event_service:app --port 8100
Run (Windows):
    set STARLINK_EVENTS_LOG=C:\\starlink_win\\results\\events.jsonl
    uvicorn palantir_integration.event_service:app --port 8100
"""

from __future__ import annotations

import asyncio
import os
import time
from pathlib import Path

import aiofiles
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse


DEFAULT_EVENTS_LOG = "/mnt/c/starlink_win/results/events.jsonl"
EVENTS_LOG_PATH = Path(os.getenv("STARLINK_EVENTS_LOG", DEFAULT_EVENTS_LOG))
KEEPALIVE_SECONDS = 15.0
POLL_INTERVAL_SECONDS = 0.1

app = FastAPI(title="Starlink Event Bridge (Pandora-hybrid)")

# CORS — Phase 2 Vite dev server runs at :5173. Explicit origins only;
# SSE subscription is GET-only and localhost-bound.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict:
    exists = EVENTS_LOG_PATH.exists()
    return {
        "status": "ok",
        "log_path": str(EVENTS_LOG_PATH),
        "log_exists": exists,
        "log_size_bytes": EVENTS_LOG_PATH.stat().st_size if exists else 0,
    }


async def _tail_events(path: Path):
    """Yield each newly-appended line from ``path`` as an SSE ``data:`` frame.

    Starts from end-of-file at connect time (no replay). If the file does
    not exist yet, waits for it. Sends a ``: keepalive`` comment frame
    every KEEPALIVE_SECONDS to prevent EventSource idle-disconnects.
    """
    while not path.exists():
        await asyncio.sleep(POLL_INTERVAL_SECONDS)

    last_keepalive = time.monotonic()
    async with aiofiles.open(path, mode="r", encoding="utf-8") as fh:
        await fh.seek(0, os.SEEK_END)
        while True:
            line = await fh.readline()
            if line:
                line = line.rstrip("\n")
                if line:
                    yield f"data: {line}\n\n"
                continue
            now = time.monotonic()
            if now - last_keepalive >= KEEPALIVE_SECONDS:
                yield ": keepalive\n\n"
                last_keepalive = now
            await asyncio.sleep(POLL_INTERVAL_SECONDS)


@app.get("/events/stream")
async def events_stream() -> StreamingResponse:
    return StreamingResponse(
        _tail_events(EVENTS_LOG_PATH),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
