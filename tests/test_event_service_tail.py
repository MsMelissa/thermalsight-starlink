"""Rotation-tolerance test for the FastAPI SSE tail.

Guards against the Phase 1 supplement's target bug: ``EventEmitter.__init__``
renames ``events.jsonl`` aside on every Isaac Sim launch and creates a fresh
file. A naive tail would stay bound to the renamed inode and miss every live
event. ``_tail_events`` must notice the inode change and reopen.

Tests drive the async generator by scheduling ``__anext__()`` as a task so the
generator has a chance to open the file and reach its poll loop before the
test mutates the file. Writing to the file BEFORE the generator opens would
trip seek-to-EOF semantics and produce deceptive timeouts.
"""

import asyncio
import json

import pytest

from palantir_integration import event_service
from palantir_integration.event_service import _tail_events


def _append_line(path, payload_dict, event_type):
    line = json.dumps({"event_type": event_type, "payload": payload_dict}) + "\n"
    with open(path, "a", encoding="utf-8") as f:
        f.write(line)


@pytest.mark.asyncio
async def test_initial_open_seeks_to_eof_no_replay(tmp_path, monkeypatch):
    """Fresh subscribers must NOT see events already in the file at open time."""
    monkeypatch.setattr(event_service, "POLL_INTERVAL_SECONDS", 0.02)

    events_path = tmp_path / "events.jsonl"
    _append_line(events_path, {"marker": "pre-existing"}, "telemetry")

    gen = _tail_events(events_path)
    try:
        # Schedule __anext__ first so the generator opens and seeks to EOF
        # before we mutate the file.
        pending = asyncio.create_task(gen.__anext__())
        await asyncio.sleep(0.15)

        # Appended AFTER open + seek — this is what the tail should yield.
        _append_line(events_path, {"marker": "fresh"}, "telemetry")

        msg = await asyncio.wait_for(pending, timeout=2.0)
        assert msg.startswith("data: ")
        assert msg.endswith("\n\n")
        assert '"fresh"' in msg
        assert '"pre-existing"' not in msg
    finally:
        await gen.aclose()


@pytest.mark.asyncio
async def test_tail_reopens_after_rotation(tmp_path, monkeypatch):
    """EventEmitter's rename+recreate must not break an active SSE subscription."""
    monkeypatch.setattr(event_service, "POLL_INTERVAL_SECONDS", 0.02)
    monkeypatch.setattr(event_service, "ROTATE_CHECK_INTERVAL_SECONDS", 0.1)

    events_path = tmp_path / "events.jsonl"
    events_path.write_text("", encoding="utf-8")

    gen = _tail_events(events_path)
    try:
        # First yield: write a line to the original inode after the generator
        # has opened and seeked to EOF.
        first_pending = asyncio.create_task(gen.__anext__())
        await asyncio.sleep(0.15)

        original_inode = events_path.stat().st_ino
        _append_line(events_path, {"n": 1}, "telemetry")

        first = await asyncio.wait_for(first_pending, timeout=2.0)
        assert '"telemetry"' in first

        # Second yield: schedule it before we rotate so the generator is
        # already polling when the rotation happens.
        second_pending = asyncio.create_task(gen.__anext__())
        await asyncio.sleep(0.1)

        # Simulate EventEmitter rotation: rename old, recreate fresh, append.
        backup = tmp_path / "events-20260101T000000Z.jsonl"
        events_path.rename(backup)
        events_path.write_text("", encoding="utf-8")
        _append_line(events_path, {"rack_id": "rack_11"}, "thermal_alert")

        # Sanity: rotation actually produced a new inode.
        assert events_path.stat().st_ino != original_inode

        # Within ~1 rotation-check interval the tail should reopen from the
        # start of the new inode and yield the event written there.
        second = await asyncio.wait_for(second_pending, timeout=3.0)
        assert '"thermal_alert"' in second
        assert '"rack_11"' in second
    finally:
        await gen.aclose()
