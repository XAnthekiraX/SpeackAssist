"""Unit tests for the Session service (docs/backend/MODULES.md, BUSINESS_RULES.md)."""

from __future__ import annotations

import pytest

from speakassist.application.session_service import SessionService
from speakassist.domain.errors import (
    SessionAlreadyActiveError,
    SessionNotActiveError,
    SessionNotFoundError,
)
from speakassist.domain.models import (
    SESSION_STATUS_ACTIVE,
    SESSION_STATUS_ENDED,
    SPEAKER_INTERVIEWER,
    SPEAKER_USER,
    TRANSLATION_MODE_ALL,
    TRANSLATION_MODE_LATEST,
    TranscriptSegment,
)


class FakeEvents:
    def __init__(self) -> None:
        self.emitted: list[tuple[str, dict]] = []

    def emit(self, session_id: str, payload: dict) -> None:
        self.emitted.append((session_id, payload))


@pytest.fixture()
def events() -> FakeEvents:
    return FakeEvents()


@pytest.fixture()
def service(events: FakeEvents) -> SessionService:
    return SessionService(events=events)


def test_create_session_starts_active(service: SessionService):
    session = service.create_session("context", "en", "qwen2.5:7b")
    assert session.status == SESSION_STATUS_ACTIVE
    assert session.model == "qwen2.5:7b"
    assert session.language == "en"
    assert service.get_active_session() is session


def test_create_session_with_null_language(service: SessionService):
    session = service.create_session("context", None, "qwen2.5:7b")
    assert session.language is None


def test_create_session_stores_answer_level(service: SessionService):
    session = service.create_session("context", "en", "qwen2.5:7b", answer_level="b1")
    assert session.answer_level == "b1"


def test_create_session_answer_level_defaults_to_none(service: SessionService):
    session = service.create_session("c2", "en", "m")
    assert session.answer_level is None


def test_create_second_session_while_active_is_rejected(service: SessionService):
    service.create_session("ctx", "en", "qwen2.5:7b")
    with pytest.raises(SessionAlreadyActiveError):
        service.create_session("ctx2", "en", "qwen2.5:7b")


def test_get_session_returns_session(service: SessionService):
    session = service.create_session("ctx", "en", "qwen2.5:7b")
    assert service.get_session(session.session_id) is session


def test_get_unknown_session_raises(service: SessionService):
    with pytest.raises(SessionNotFoundError):
        service.get_session("00000000-0000-0000-0000-000000000000")


def test_stop_session_ends_and_clears_active(service: SessionService, events: FakeEvents):
    session = service.create_session("ctx", "en", "qwen2.5:7b")
    stopped = service.stop_session(session.session_id)
    assert stopped.status == SESSION_STATUS_ENDED
    assert stopped.end_time is not None
    assert service.get_active_session() is None


def test_stop_ended_session_is_rejected(service: SessionService):
    session = service.create_session("ctx", "en", "qwen2.5:7b")
    service.stop_session(session.session_id)
    with pytest.raises(SessionNotActiveError):
        service.stop_session(session.session_id)


def test_stop_unknown_session_raises(service: SessionService):
    with pytest.raises(SessionNotFoundError):
        service.stop_session("00000000-0000-0000-0000-000000000000")


def test_stop_emits_session_ended_event(service: SessionService, events: FakeEvents):
    session = service.create_session("ctx", "en", "qwen2.5:7b")
    service.stop_session(session.session_id)
    assert len(events.emitted) == 1
    payload = events.emitted[0][1]
    assert payload["event"] == "session_ended"
    assert payload["session_id"] == session.session_id


def test_set_speaker_updates_speaker_mode(service: SessionService):
    session = service.create_session("ctx", "en", "qwen2.5:7b")
    assert session.speaker_mode == SPEAKER_INTERVIEWER
    service.set_speaker(session.session_id, SPEAKER_USER)
    assert session.speaker_mode == SPEAKER_USER
    service.set_speaker(session.session_id, SPEAKER_INTERVIEWER)
    assert session.speaker_mode == SPEAKER_INTERVIEWER


def test_set_speaker_on_inactive_session_is_rejected(service: SessionService):
    session = service.create_session("ctx", "en", "qwen2.5:7b")
    service.stop_session(session.session_id)
    with pytest.raises(SessionNotActiveError):
        service.set_speaker(session.session_id, SPEAKER_USER)


def test_set_translation_mode_updates_mode(service: SessionService):
    session = service.create_session("ctx", "en", "qwen2.5:7b")
    # Default translates every segment; the setter switches the strategy.
    assert session.translation_mode == TRANSLATION_MODE_ALL
    service.set_translation_mode(session.session_id, TRANSLATION_MODE_LATEST)
    assert session.translation_mode == TRANSLATION_MODE_LATEST
    service.set_translation_mode(session.session_id, TRANSLATION_MODE_ALL)
    assert session.translation_mode == TRANSLATION_MODE_ALL


def test_set_translation_mode_on_inactive_session_is_rejected(service: SessionService):
    session = service.create_session("ctx", "en", "qwen2.5:7b")
    service.stop_session(session.session_id)
    with pytest.raises(SessionNotActiveError):
        service.set_translation_mode(session.session_id, TRANSLATION_MODE_ALL)


def test_last_interviewer_segment_returns_most_recent(service: SessionService):
    session = service.create_session("ctx", "en", "qwen2.5:7b")
    assert service.last_interviewer_segment(session.session_id) is None
    session.segments.append(
        TranscriptSegment(segment_id=1, text="Q1", language="en", start_time=0.0, end_time=1.0, speaker=SPEAKER_INTERVIEWER)
    )
    session.segments.append(
        TranscriptSegment(segment_id=2, text="A1", language="en", start_time=1.0, end_time=2.0, speaker=SPEAKER_USER)
    )
    session.segments.append(
        TranscriptSegment(segment_id=3, text="Q2", language="en", start_time=2.0, end_time=3.0, speaker=SPEAKER_INTERVIEWER)
    )
    last = service.last_interviewer_segment(session.session_id)
    assert last is not None
    assert last.segment_id == 3
    assert last.text == "Q2"
