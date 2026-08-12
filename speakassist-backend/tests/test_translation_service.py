"""Unit tests for the translation service (docs/backend/BUSINESS_RULES.md).

The translation unit is the whole speaker-turn bubble. ``all`` mode
re-translates the accumulated bubble text continuously (latest-wins);
``latest`` mode translates only the most recent bubble once the turn ends
(speaker toggle, silence, or pause gap). Bubbles are translated through the
Google Translate web endpoint (fake here), not the LLM.

Each successful translation is persisted on the last segment of the bubble
(``TranscriptSegment.translated_text``) so the Markdown export renders the
chat log with original + translation.
"""

from __future__ import annotations

import asyncio

import pytest

from speakassist.application.session_service import SessionService
from speakassist.application.translation_service import TranslationService
from speakassist.domain.models import (
    TRANSLATION_MODE_ALL,
    TRANSLATION_MODE_LATEST,
    TranscriptSegment,
)


class FakeEvents:
    def __init__(self) -> None:
        self.emitted: list[dict] = []

    def emit(self, session_id: str, payload: dict) -> None:
        self.emitted.append(payload)


class FakeTranslator:
    def __init__(self, output: str = "Hola.", error: Exception | None = None) -> None:
        self.output = output
        self.error = error
        self.calls: list[tuple[str, str, str | None]] = []

    async def translate(
        self,
        text: str,
        target_language: str = "es",
        source_language: str | None = None,
    ) -> str:
        self.calls.append((text, target_language, source_language))
        if self.error is not None:
            raise self.error
        return self.output


@pytest.fixture()
def session_service() -> SessionService:
    return SessionService()


def _service(session_service, translator, events) -> TranslationService:
    return TranslationService(
        session_service=session_service,
        translation_client=translator,
        events=events,
    )


def _session(session_service):
    return session_service.create_session("ctx", "en", "qwen2.5:7b")


def _translated(events):
    return [e for e in events.emitted if e["event"] == "segment_translated"]


def _translation_of(session_service, session, segment_id: int) -> str | None:
    """The translation persisted on a segment (None when not translated)."""
    for segment in session_service.get_session(session.session_id).segments:
        if segment.segment_id == segment_id:
            return segment.translated_text
    return None


def _ingest(session_service, service, session, segment_id, text, language, speaker):
    """Mirror transcription_service._ingest_segment: append + hand-off."""
    session.segments.append(
        TranscriptSegment(
            segment_id=segment_id,
            text=text,
            language=language,
            start_time=float(segment_id),
            end_time=float(segment_id) + 1.0,
            speaker=speaker,
        )
    )
    service.on_new_segment(session.session_id, segment_id, text, language, speaker)


async def _wait_for(predicate, timeout: float = 1.0) -> None:
    deadline = asyncio.get_event_loop().time() + timeout
    while asyncio.get_event_loop().time() < deadline:
        if predicate():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("condition not met within timeout")


@pytest.mark.asyncio
async def test_all_mode_translates_whole_bubble_latest_wins(session_service):
    events = FakeEvents()
    translator = FakeTranslator(output="Hola.")
    service = _service(session_service, translator, events)
    session = _session(session_service)
    session.translation_mode = TRANSLATION_MODE_ALL
    service.start_session(session.session_id)

    # Both segments are queued synchronously; only the newest accumulation
    # survives (latest-wins), covering the WHOLE bubble text.
    _ingest(session_service, service, session, 1, "Hello.", "en", "interviewer")
    _ingest(session_service, service, session, 2, "How are you?", "en", "interviewer")
    await _wait_for(lambda: len(_translated(events)) == 1)

    assert translator.calls[-1][0] == "Hello. How are you?"
    assert translator.calls[-1][1] == "es"
    assert translator.calls[-1][2] == "en"
    assert _translated(events)[0]["segment_id"] == "2"
    assert _translated(events)[0]["translated_text"] == "Hola."
    # The translation is persisted on the last segment of the bubble only.
    assert _translation_of(session_service, session, 1) is None
    assert _translation_of(session_service, session, 2) == "Hola."
    service.end_session(session.session_id)


@pytest.mark.asyncio
async def test_all_mode_emits_a_translation_for_each_bubble(session_service):
    events = FakeEvents()
    translator = FakeTranslator(output="Hola.")
    service = _service(session_service, translator, events)
    session = _session(session_service)
    session.translation_mode = TRANSLATION_MODE_ALL
    service.start_session(session.session_id)

    # Bubble 1: interviewer. Bubble 2: user (speaker change ends bubble 1).
    _ingest(session_service, service, session, 1, "Question?", "en", "interviewer")
    await _wait_for(lambda: len(_translated(events)) == 1)
    _ingest(session_service, service, session, 2, "My answer.", "en", "user")
    await _wait_for(lambda: len(_translated(events)) == 2)

    assert [e["segment_id"] for e in _translated(events)] == ["1", "2"]
    assert _translation_of(session_service, session, 1) == "Hola."
    assert _translation_of(session_service, session, 2) == "Hola."
    service.end_session(session.session_id)


@pytest.mark.asyncio
async def test_latest_mode_does_not_translate_during_speech(session_service):
    events = FakeEvents()
    translator = FakeTranslator(output="Hola.")
    service = _service(session_service, translator, events)
    session = _session(session_service)
    session.translation_mode = TRANSLATION_MODE_LATEST
    service.start_session(session.session_id)

    _ingest(session_service, service, session, 1, "Hello.", "en", "interviewer")
    _ingest(session_service, service, session, 2, "How are you?", "en", "interviewer")
    await asyncio.sleep(0.05)

    assert events.emitted == []
    assert translator.calls == []
    assert _translation_of(session_service, session, 1) is None
    assert _translation_of(session_service, session, 2) is None
    service.end_session(session.session_id)


@pytest.mark.asyncio
async def test_latest_mode_translates_whole_bubble_on_turn_end(session_service):
    events = FakeEvents()
    translator = FakeTranslator(output="Hola.")
    service = _service(session_service, translator, events)
    session = _session(session_service)
    session.translation_mode = TRANSLATION_MODE_LATEST
    service.start_session(session.session_id)

    _ingest(session_service, service, session, 1, "Hello.", "en", "interviewer")
    _ingest(session_service, service, session, 2, "How are you?", "en", "interviewer")
    service.on_turn_end(session.session_id)
    await _wait_for(lambda: len(_translated(events)) == 1)

    assert translator.calls[-1][0] == "Hello. How are you?"
    assert _translated(events)[0]["segment_id"] == "2"
    assert _translation_of(session_service, session, 1) is None
    assert _translation_of(session_service, session, 2) == "Hola."
    service.end_session(session.session_id)


@pytest.mark.asyncio
async def test_latest_mode_translates_on_silence(session_service):
    events = FakeEvents()
    translator = FakeTranslator(output="Hola.")
    service = _service(session_service, translator, events)
    session = _session(session_service)
    session.translation_mode = TRANSLATION_MODE_LATEST
    service.start_session(session.session_id)

    _ingest(session_service, service, session, 1, "Hello.", "en", "interviewer")
    service.on_silence(session.session_id)
    await _wait_for(lambda: len(_translated(events)) == 1)

    assert _translated(events)[0]["segment_id"] == "1"
    assert _translation_of(session_service, session, 1) == "Hola."
    service.end_session(session.session_id)


@pytest.mark.asyncio
async def test_latest_mode_only_most_recent_bubble_is_translated(session_service):
    events = FakeEvents()
    translator = FakeTranslator(output="Hola.")
    service = _service(session_service, translator, events)
    session = _session(session_service)
    session.translation_mode = TRANSLATION_MODE_LATEST
    service.start_session(session.session_id)

    # Bubble 1 ends and is queued, then bubble 2 ends; only bubble 2 survives.
    _ingest(session_service, service, session, 1, "Question?", "en", "interviewer")
    service.on_turn_end(session.session_id)
    _ingest(session_service, service, session, 2, "My answer.", "en", "user")
    service.on_turn_end(session.session_id)
    await _wait_for(lambda: len(_translated(events)) == 1)

    assert _translated(events)[0]["segment_id"] == "2"
    assert _translation_of(session_service, session, 1) is None
    assert _translation_of(session_service, session, 2) == "Hola."
    service.end_session(session.session_id)


@pytest.mark.asyncio
async def test_speaker_change_ends_previous_bubble_in_latest_mode(session_service):
    events = FakeEvents()
    translator = FakeTranslator(output="Hola.")
    service = _service(session_service, translator, events)
    session = _session(session_service)
    session.translation_mode = TRANSLATION_MODE_LATEST
    service.start_session(session.session_id)

    # The speaker change finalizes the interviewer bubble; the user bubble is
    # the most recent one and gets translated when it ends.
    _ingest(session_service, service, session, 1, "Question?", "en", "interviewer")
    _ingest(session_service, service, session, 2, "My answer.", "en", "user")
    service.on_turn_end(session.session_id)
    await _wait_for(lambda: len(_translated(events)) == 1)

    assert _translated(events)[0]["segment_id"] == "2"
    assert translator.calls[-1][0] == "My answer."
    assert _translation_of(session_service, session, 1) is None
    assert _translation_of(session_service, session, 2) == "Hola."
    service.end_session(session.session_id)


@pytest.mark.asyncio
async def test_spanish_bubbles_are_skipped(session_service):
    events = FakeEvents()
    translator = FakeTranslator(output="Hola.")
    service = _service(session_service, translator, events)
    session = _session(session_service)
    session.translation_mode = TRANSLATION_MODE_ALL
    service.start_session(session.session_id)

    _ingest(session_service, service, session, 1, "Hola.", "es", "interviewer")
    service.on_turn_end(session.session_id)
    await asyncio.sleep(0.05)

    assert events.emitted == []
    assert translator.calls == []
    assert _translation_of(session_service, session, 1) is None
    service.end_session(session.session_id)


@pytest.mark.asyncio
async def test_portuguese_bubble_passes_source_language(session_service):
    events = FakeEvents()
    translator = FakeTranslator(output="Olá.")
    service = _service(session_service, translator, events)
    session = _session(session_service)
    session.translation_mode = TRANSLATION_MODE_LATEST
    service.start_session(session.session_id)

    _ingest(session_service, service, session, 1, "Olá, tudo bem?", "pt", "interviewer")
    service.on_turn_end(session.session_id)
    await _wait_for(lambda: len(_translated(events)) == 1)

    assert translator.calls[-1][0] == "Olá, tudo bem?"
    assert translator.calls[-1][1] == "es"
    assert translator.calls[-1][2] == "pt"
    assert _translation_of(session_service, session, 1) == "Olá."
    service.end_session(session.session_id)


@pytest.mark.asyncio
async def test_translation_failure_logs_and_emits_nothing(session_service):
    events = FakeEvents()
    translator = FakeTranslator(error=RuntimeError("boom"))
    service = _service(session_service, translator, events)
    session = _session(session_service)
    session.translation_mode = TRANSLATION_MODE_LATEST
    service.start_session(session.session_id)

    _ingest(session_service, service, session, 1, "Hello.", "en", "interviewer")
    service.on_turn_end(session.session_id)
    await asyncio.sleep(0.05)

    assert events.emitted == []
    assert _translation_of(session_service, session, 1) is None
    service.end_session(session.session_id)


@pytest.mark.asyncio
async def test_stopped_session_discards_queued_translations(session_service):
    events = FakeEvents()
    translator = FakeTranslator(output="Hola.")
    service = _service(session_service, translator, events)
    session = _session(session_service)
    session.translation_mode = TRANSLATION_MODE_LATEST
    service.start_session(session.session_id)
    session_service.stop_session(session.session_id)

    _ingest(session_service, service, session, 1, "Hello.", "en", "interviewer")
    service.on_turn_end(session.session_id)
    await asyncio.sleep(0.05)

    assert events.emitted == []
    assert _translation_of(session_service, session, 1) is None
    service.end_session(session.session_id)


@pytest.mark.asyncio
async def test_latest_mode_last_bubble_translated_before_end_session(session_service):
    """The stop flow (on_turn_end + wait_idle before end_session) preserves
    the final bubble translation in ``latest`` mode."""
    events = FakeEvents()
    translator = FakeTranslator(output="Hola.")
    service = _service(session_service, translator, events)
    session = _session(session_service)
    session.translation_mode = TRANSLATION_MODE_LATEST
    service.start_session(session.session_id)

    _ingest(session_service, service, session, 1, "Hello.", "en", "interviewer")
    service.on_turn_end(session.session_id)
    await service.wait_idle(session.session_id)
    service.end_session(session.session_id)

    assert len(_translated(events)) == 1
    assert _translated(events)[0]["segment_id"] == "1"
    assert _translation_of(session_service, session, 1) == "Hola."


@pytest.mark.asyncio
async def test_wait_idle_with_empty_queue_returns_immediately(session_service):
    events = FakeEvents()
    translator = FakeTranslator(output="Hola.")
    service = _service(session_service, translator, events)
    session = _session(session_service)
    service.start_session(session.session_id)
    await service.wait_idle(session.session_id, timeout_seconds=1.0)
    service.end_session(session.session_id)


@pytest.mark.asyncio
async def test_end_session_cancels_worker_without_error(session_service):
    events = FakeEvents()
    translator = FakeTranslator(output="Hola.")
    service = _service(session_service, translator, events)
    session = _session(session_service)
    session.translation_mode = TRANSLATION_MODE_LATEST
    service.start_session(session.session_id)

    _ingest(session_service, service, session, 1, "Hello.", "en", "interviewer")
    service.on_turn_end(session.session_id)
    service.end_session(session.session_id)
    # No error: queue state dropped and the worker was cancelled.
    assert session.session_id not in service._queues
    assert session.session_id not in service._turns
