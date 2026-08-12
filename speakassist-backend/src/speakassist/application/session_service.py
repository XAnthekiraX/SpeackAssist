"""Session application service.

Module contract in docs/backend/MODULES.md:

- Create and start a session.
- Stop a session.
- Retrieve a session status.
- Hold the single-active-session invariant.
- Store pre-session context, selected model, and language override.
- Store transcript segments, questions, and suggested answers in memory.

Session invariants in docs/backend/BUSINESS_RULES.md:

- At most one active session exists at any time.
- Creating a session while another is active returns ``SESSION_ALREADY_ACTIVE``.
- Stopping an already ended session returns ``SESSION_NOT_ACTIVE``.
"""

from __future__ import annotations

import logging
from typing import Protocol

from speakassist.domain.errors import (
    SessionAlreadyActiveError,
    SessionNotActiveError,
    SessionNotFoundError,
)
from speakassist.domain.events import (
    EVENT_SESSION_ENDED,
    SessionEndedEvent,
    with_event_type,
)
from speakassist.domain.models import (
    SESSION_STATUS_ACTIVE,
    SESSION_STATUS_ENDED,
    SPEAKER_INTERVIEWER,
    Session,
    TranscriptSegment,
    _utcnow,
)
from speakassist.logging.json_formatter import (
    EVENT_SESSION_STARTED,
    EVENT_SESSION_STOPPED,
)

logger = logging.getLogger("speakassist.application.session")


class EventSink(Protocol):
    """Minimal event emission used by services."""

    def emit(self, session_id: str, payload: dict) -> None: ...


class SessionService:
    """Owns the in-memory session store and the single-active invariant."""

    def __init__(self, events: EventSink | None = None) -> None:
        self._sessions: dict[str, Session] = {}
        self._active_session: Session | None = None
        self._events = events

    def create_session(
        self,
        pre_session_context: str,
        language: str | None,
        model: str,
        answer_level: str | None = None,
    ) -> Session:
        if self._active_session is not None:
            raise SessionAlreadyActiveError()
        session = Session(
            language=language,
            model=model,
            pre_session_context=pre_session_context,
            answer_level=answer_level,
        )
        self._sessions[session.session_id] = session
        self._active_session = session
        logger.info(
            "Session started",
            extra={
                "event": EVENT_SESSION_STARTED,
                "session_id": session.session_id,
                "extra": {"language": session.effective_language, "model": session.model},
            },
        )
        return session

    def get_session(self, session_id: str) -> Session:
        session = self._sessions.get(session_id)
        if session is None:
            raise SessionNotFoundError()
        return session

    def get_active_session(self) -> Session | None:
        return self._active_session

    def set_speaker(self, session_id: str, speaker: str) -> Session:
        """Set the current speaker role for the session (Speaker Toggle).

        Raises ``SessionNotActiveError`` when the session is not active.
        """
        session = self.get_session(session_id)
        if session.status != SESSION_STATUS_ACTIVE:
            raise SessionNotActiveError()
        session.speaker_mode = speaker
        return session

    def set_translation_mode(self, session_id: str, mode: str) -> Session:
        """Set the real-time translation strategy (``latest`` or ``all``)."""
        session = self.get_session(session_id)
        if session.status != SESSION_STATUS_ACTIVE:
            raise SessionNotActiveError()
        session.translation_mode = mode
        return session

    def last_interviewer_segment(self, session_id: str) -> TranscriptSegment | None:
        """The most recent segment tagged as ``interviewer``, if any."""
        session = self.get_session(session_id)
        for segment in reversed(session.segments):
            if segment.speaker == SPEAKER_INTERVIEWER:
                return segment
        return None

    def stop_session(self, session_id: str) -> Session:
        session = self.get_session(session_id)
        if session.status != SESSION_STATUS_ACTIVE:
            raise SessionNotActiveError()
        session.status = SESSION_STATUS_ENDED
        session.end_time = _utcnow()
        if self._active_session is session:
            self._active_session = None
        logger.info(
            "Session stopped",
            extra={"event": EVENT_SESSION_STOPPED, "session_id": session.session_id},
        )
        if self._events is not None:
            payload = with_event_type(EVENT_SESSION_ENDED, SessionEndedEvent(session.session_id).to_payload())
            self._events.emit(session.session_id, payload)
        return session
