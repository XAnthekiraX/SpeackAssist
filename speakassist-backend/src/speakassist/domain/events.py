"""WebSocket event payload types.

Event types and payloads follow docs/backend/DTOs.md and
docs/backend/ENDPOINTS.md. Every event is a JSON object with an ``event``
string field.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Protocol


class EventBroadcaster(Protocol):
    """Publishes JSON event payloads for a session's events channel."""

    def emit(self, session_id: str, payload: dict[str, Any]) -> None: ...


@dataclass(frozen=True)
class AudioWsConnectedEvent:
    session_id: str

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TranscriptSegmentEvent:
    session_id: str
    segment_id: str
    text: str
    language: str
    speaker: str
    start_time: float
    end_time: float

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SegmentTranslatedEvent:
    session_id: str
    segment_id: str
    translated_text: str

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QuestionDetectedEvent:
    session_id: str
    question_id: str
    text: str
    language: str

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SuggestionReadyEvent:
    session_id: str
    question_id: str
    translated_text: str
    answer: str
    translated_answer: str

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SuggestionFailedEvent:
    session_id: str
    question_id: str
    error_code: str
    message: str

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SessionEndedEvent:
    session_id: str

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ErrorEvent:
    session_id: str | None
    code: str
    message: str

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)


# Event type constants (the ``event`` discriminator field).
EVENT_AUDIO_WS_CONNECTED = "audio_ws_connected"
EVENT_TRANSCRIPT_SEGMENT = "transcript_segment"
EVENT_SEGMENT_TRANSLATED = "segment_translated"
EVENT_QUESTION_DETECTED = "question_detected"
EVENT_SUGGESTION_READY = "suggestion_ready"
EVENT_SUGGESTION_FAILED = "suggestion_failed"
EVENT_SESSION_ENDED = "session_ended"
EVENT_ERROR = "error"


def with_event_type(event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Return the payload dict prefixed with the ``event`` discriminator."""
    return {"event": event_type, **payload}
