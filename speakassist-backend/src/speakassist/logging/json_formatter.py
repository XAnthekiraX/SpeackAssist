"""Structured JSON logging.

Contract in docs/backend/LOGGING.md: every log line is a single JSON object
with the fields ``ts``, ``level``, ``logger``, ``event``, ``message``,
``session_id`` and ``extra``.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

# Required event identifiers from docs/backend/LOGGING.md.
EVENT_SESSION_STARTED = "session_started"
EVENT_SESSION_STOPPED = "session_stopped"
EVENT_AUDIO_WS_CONNECTED = "audio_ws_connected"
EVENT_AUDIO_WS_CLOSED = "audio_ws_closed"
EVENT_SEGMENT_TRANSCRIBED = "segment_transcribed"
EVENT_QUESTION_DETECTED = "question_detected"
EVENT_SUGGESTION_REQUESTED = "suggestion_requested"
EVENT_SUGGESTION_READY = "suggestion_ready"
EVENT_SUGGESTION_FAILED = "suggestion_failed"
EVENT_EXPORT_GENERATED = "export_generated"
EVENT_OLLAMA_UNAVAILABLE = "ollama_unavailable"
EVENT_INTERNAL_ERROR = "internal_error"


class JsonFormatter(logging.Formatter):
    """Format log records as one-line JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "level": record.levelname.upper(),
            "logger": record.name,
            "event": getattr(record, "event", None),
            "message": record.getMessage(),
            "session_id": getattr(record, "session_id", None),
            "extra": getattr(record, "extra", None),
        }
        if record.exc_info:
            payload["extra"] = {"stack_trace": self.formatException(record.exc_info)}
        return json.dumps(payload, ensure_ascii=False, default=str)


def setup_logging(level: str) -> None:
    """Configure the root logger with the JSON formatter.

    ``level`` must be one of debug, info, warning, error (already validated
    by ``Settings``).
    """
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
    # Keep uvicorn access logs readable but structured through the same formatter.
    for name in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.handlers = [handler]
        logger.propagate = False
