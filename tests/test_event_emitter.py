"""Unit tests for EventEmitter — JSONL writer for the Pandora-hybrid bridge.

Pure-Python; no Kit / Isaac / Pegasus dependencies.
"""

import json

import pytest

from thermalsight_ooda.event_emitter import EventEmitter


def test_init_creates_parent_dir(tmp_path):
    log_path = tmp_path / "nested" / "sub" / "events.jsonl"
    emitter = EventEmitter(log_path)
    try:
        assert log_path.parent.is_dir()
        assert log_path.exists()
    finally:
        emitter.close()


def test_emit_writes_event_type_and_payload(tmp_path):
    log_path = tmp_path / "events.jsonl"
    emitter = EventEmitter(log_path)
    try:
        emitter.emit("thermal_alert", {"rack_id": "rack_11", "temperature_c": 86.1})
    finally:
        emitter.close()

    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    parsed = json.loads(lines[0])
    assert parsed == {
        "event_type": "thermal_alert",
        "payload": {"rack_id": "rack_11", "temperature_c": 86.1},
    }


def test_rotate_on_existing_file(tmp_path):
    log_path = tmp_path / "events.jsonl"
    log_path.write_text("stale\n", encoding="utf-8")

    emitter = EventEmitter(log_path)
    try:
        emitter.emit("phase_change", {"from": "PATROL", "to": "INVESTIGATE"})
    finally:
        emitter.close()

    backups = sorted(p for p in tmp_path.iterdir() if p.name.startswith("events-"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == "stale\n"

    fresh = log_path.read_text(encoding="utf-8").splitlines()
    assert len(fresh) == 1
    assert json.loads(fresh[0])["event_type"] == "phase_change"


def test_close_is_idempotent_and_emit_after_close_raises(tmp_path):
    emitter = EventEmitter(tmp_path / "events.jsonl")
    emitter.close()
    emitter.close()  # no error
    with pytest.raises(ValueError):
        emitter.emit("telemetry", {})
