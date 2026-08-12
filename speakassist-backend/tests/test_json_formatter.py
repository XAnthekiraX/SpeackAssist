"""Unit tests for the JSON log formatter (docs/backend/LOGGING.md)."""

from __future__ import annotations

import json
import logging

from speakassist.logging.json_formatter import JsonFormatter


def _format(event: str | None = None, session_id: str | None = None, extra: object | None = None):
    record = logging.LogRecord(
        name="speakassist.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello %s",
        args=("world",),
        exc_info=None,
    )
    if event is not None:
        record.event = event
    if session_id is not None:
        record.session_id = session_id
    if extra is not None:
        record.extra = extra
    return json.loads(JsonFormatter().format(record))


def test_required_fields_present():
    payload = _format(event="session_started", session_id="abc", extra={"k": 1})
    assert set(payload) == {"ts", "level", "logger", "event", "message", "session_id", "extra"}
    assert payload["level"] == "INFO"
    assert payload["logger"] == "speakassist.test"
    assert payload["event"] == "session_started"
    assert payload["message"] == "hello world"
    assert payload["session_id"] == "abc"
    assert payload["extra"] == {"k": 1}


def test_timestamp_is_rfc3339_utc_with_z():
    payload = _format()
    assert payload["ts"].endswith("Z")


def test_defaults_when_missing():
    payload = _format()
    assert payload["event"] is None
    assert payload["session_id"] is None
    assert payload["extra"] is None


def test_exc_info_becomes_stack_trace_extra():
    try:
        raise ValueError("boom")
    except ValueError:
        import sys

        record = logging.LogRecord(
            name="speakassist.test",
            level=logging.ERROR,
            pathname=__file__,
            lineno=1,
            msg="failed",
            args=(),
            exc_info=sys.exc_info(),
        )
    payload = json.loads(JsonFormatter().format(record))
    assert "stack_trace" in payload["extra"]
    assert "ValueError: boom" in payload["extra"]["stack_trace"]


def test_message_is_rendered_with_args():
    payload = _format()
    assert payload["message"] == "hello world"
