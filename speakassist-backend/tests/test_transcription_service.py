"""Unit tests for the transcription service (docs/backend/BUSINESS_RULES.md).

Pause-based question detection is disabled; the pipeline tags segments with
the current speaker and hands them to the Translation service.
"""

from __future__ import annotations

import pytest

from speakassist.application.session_service import SessionService
from speakassist.application.transcription_service import TranscriptionService
from speakassist.domain.errors import TranscriptionError
from speakassist.domain.models import SPEAKER_INTERVIEWER, SPEAKER_USER
from speakassist.infrastructure.whisper_engine import WhisperSegment


class FakeEvents:
    def __init__(self) -> None:
        self.emitted: list[dict] = []

    def emit(self, session_id: str, payload: dict) -> None:
        self.emitted.append(payload)


class FakeWhisper:
    def __init__(self, segments: list[WhisperSegment], language: str = "en") -> None:
        self._segments = segments
        self._language = language
        self.calls: list[tuple[bytes, str | None]] = []

    def transcribe(self, audio: bytes, language: str | None) -> tuple[list[WhisperSegment], str]:
        self.calls.append((audio, language))
        return self._segments, self._language


class FakeOllama:
    async def generate(self, model: str, prompt: str) -> str:
        return "TRANSLATION: Hola."


class FakeTranslation:
    """Records handed-off segments without contacting Ollama."""

    def __init__(self) -> None:
        self.segments: list[tuple[str, int, str, str, str]] = []
        self.silences: list[str] = []
        self.started: list[str] = []
        self.ended: list[str] = []

    def start_session(self, session_id: str) -> None:
        self.started.append(session_id)

    def end_session(self, session_id: str) -> None:
        self.ended.append(session_id)

    def on_new_segment(self, session_id: str, segment_id: int, text: str, language: str, speaker: str) -> None:
        self.segments.append((session_id, segment_id, text, language, speaker))

    def on_silence(self, session_id: str) -> None:
        self.silences.append(session_id)

    def on_turn_end(self, session_id: str) -> None:
        pass


@pytest.fixture()
def session_service() -> SessionService:
    return SessionService()


def _build(
    session_service: SessionService,
    whisper: FakeWhisper,
    events: FakeEvents,
    translation: FakeTranslation | None = None,
) -> TranscriptionService:
    return TranscriptionService(
        session_service=session_service,
        whisper_engine=whisper,
        translation_service=translation or FakeTranslation(),
        events=events,
    )


def _frame(samples: int = 64000) -> bytes:
    return b"\x00\x00" * (samples // 2)


@pytest.mark.asyncio
async def test_frame_ingestion_transcribes_and_appends_segment(session_service):
    events = FakeEvents()
    whisper = FakeWhisper(
        segments=[WhisperSegment(text="Tell me about Node.js.", start=0.0, end=3.0)],
        language="en",
    )
    service = _build(session_service, whisper, events)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    service.start_stream(session.session_id)
    service.process_frame(session.session_id, _frame())
    await service.flush(session.session_id)

    assert len(session.segments) == 1
    assert session.segments[0].text == "Tell me about Node.js."
    assert whisper.calls[0][1] == "en"  # override passed to whisper
    assert events.emitted[0]["event"] == "transcript_segment"
    assert events.emitted[0]["segment_id"] == "1"
    assert events.emitted[0]["speaker"] == SPEAKER_INTERVIEWER
    service.end_stream(session.session_id)


@pytest.mark.asyncio
async def test_auto_language_resolved_from_first_segment(session_service):
    events = FakeEvents()
    whisper = FakeWhisper(
        segments=[WhisperSegment(text="Hello.", start=0.0, end=1.0)],
        language="pt",
    )
    service = _build(session_service, whisper, events)
    session = session_service.create_session("ctx", None, "qwen2.5:7b")  # auto-detect
    service.start_stream(session.session_id)
    service.process_frame(session.session_id, _frame())
    await service.flush(session.session_id)

    assert session.language == "pt"
    assert whisper.calls[0][1] is None  # first call auto-detects
    service.end_stream(session.session_id)


@pytest.mark.asyncio
async def test_segments_tagged_with_current_speaker(session_service):
    events = FakeEvents()
    whisper = FakeWhisper(
        segments=[WhisperSegment(text="Your experience?", start=0.0, end=1.0)],
        language="en",
    )
    service = _build(session_service, whisper, events)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    service.start_stream(session.session_id)
    service.process_frame(session.session_id, _frame())
    await service.flush(session.session_id)

    assert session.segments[0].speaker == SPEAKER_INTERVIEWER

    session_service.set_speaker(session.session_id, SPEAKER_USER)
    service.process_frame(session.session_id, _frame())
    await service.flush(session.session_id)
    assert session.segments[1].speaker == SPEAKER_USER
    assert events.emitted[1]["speaker"] == SPEAKER_USER
    service.end_stream(session.session_id)


@pytest.mark.asyncio
async def test_audio_received_before_toggle_keeps_old_speaker(session_service):
    """Audio captured before a speaker toggle keeps its speaker even when
    Whisper ingests it after the toggle (the async backlog race)."""
    events = FakeEvents()
    whisper = FakeWhisper(
        segments=[WhisperSegment(text="Question tail.", start=0.0, end=1.0)],
        language="en",
    )
    service = _build(session_service, whisper, events)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    service.start_stream(session.session_id)
    # Interviewer audio received but NOT yet transcribed (async worker).
    service.process_frame(session.session_id, _frame())
    # The toggle happens while the chunk is still queued.
    session_service.set_speaker(session.session_id, SPEAKER_USER)
    await service.flush(session.session_id)

    # Received BEFORE the toggle: it must stay interviewer, not "user".
    assert session.segments[0].speaker == SPEAKER_INTERVIEWER
    service.end_stream(session.session_id)


@pytest.mark.asyncio
async def test_speaker_tags_follow_receipt_order_across_toggle(session_service):
    events = FakeEvents()
    whisper = FakeWhisper(
        segments=[WhisperSegment(text="Hello.", start=0.0, end=1.0)],
        language="en",
    )
    service = _build(session_service, whisper, events)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    service.start_stream(session.session_id)
    service.process_frame(session.session_id, _frame())  # interviewer audio
    session_service.set_speaker(session.session_id, SPEAKER_USER)
    service.process_frame(session.session_id, _frame())  # user audio
    await service.flush(session.session_id)

    assert [s.speaker for s in session.segments] == [SPEAKER_INTERVIEWER, SPEAKER_USER]
    service.end_stream(session.session_id)


@pytest.mark.asyncio
async def test_frame_straddling_chunk_boundary_keeps_receipt_speaker(session_service):
    """A frame straddling a chunk boundary keeps its tag for the next chunk,
    so the receipt-time speaker survives the chunk cut."""
    events = FakeEvents()
    whisper = FakeWhisper(
        segments=[WhisperSegment(text="Hello.", start=0.0, end=1.0)],
        language="en",
    )
    service = _build(session_service, whisper, events)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    service.start_stream(session.session_id)
    # 40 KB frames against 64 KB chunks: chunk 1 = frame 1 + 24 KB of frame 2,
    # leaving 16 KB of interviewer audio (frame 2's remainder) that starts
    # chunk 2; frames 3-5 are user audio, so chunk 2 keeps the interviewer
    # tag and chunk 3 is all user.
    service.process_frame(session.session_id, _frame(40000))
    service.process_frame(session.session_id, _frame(40000))
    session_service.set_speaker(session.session_id, SPEAKER_USER)
    service.process_frame(session.session_id, _frame(40000))
    service.process_frame(session.session_id, _frame(40000))
    service.process_frame(session.session_id, _frame(40000))
    await service.flush(session.session_id)

    assert [s.speaker for s in session.segments] == [
        SPEAKER_INTERVIEWER,
        SPEAKER_INTERVIEWER,
        SPEAKER_USER,
    ]
    service.end_stream(session.session_id)


@pytest.mark.asyncio
async def test_segments_handed_to_translation(session_service):
    events = FakeEvents()
    whisper = FakeWhisper(
        segments=[WhisperSegment(text="Tell me about Node.js.", start=0.0, end=1.0)],
        language="en",
    )
    translation = FakeTranslation()
    service = _build(session_service, whisper, events, translation)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    service.start_stream(session.session_id)
    service.process_frame(session.session_id, _frame())
    await service.flush(session.session_id)

    assert session.session_id in translation.started
    assert len(translation.segments) == 1
    assert translation.segments[0][1] == 1
    assert translation.segments[0][2] == "Tell me about Node.js."
    assert translation.segments[0][3] == "en"
    assert translation.segments[0][4] == SPEAKER_INTERVIEWER

    service.end_stream(session.session_id)
    assert session.session_id in translation.ended


@pytest.mark.asyncio
async def test_silent_chunk_signals_turn_end(session_service):
    events = FakeEvents()

    class AlternatingWhisper:
        def __init__(self) -> None:
            self.calls = 0

        def transcribe(self, audio: bytes, language: str | None):
            self.calls += 1
            if self.calls == 1:
                return [WhisperSegment(text="Speech.", start=0.0, end=1.0)], "en"
            return [], "en"  # silent chunk

    translation = FakeTranslation()
    service = _build(session_service, AlternatingWhisper(), events, translation)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    service.start_stream(session.session_id)
    service.process_frame(session.session_id, _frame())
    service.process_frame(session.session_id, _frame())
    await service.flush(session.session_id)

    assert len(translation.segments) == 1
    assert translation.silences == [session.session_id]
    service.end_stream(session.session_id)


@pytest.mark.asyncio
async def test_pause_gap_between_segments_signals_turn_end(session_service):
    events = FakeEvents()
    whisper = FakeWhisper(
        segments=[
            WhisperSegment(text="First utterance.", start=0.0, end=1.0),
            WhisperSegment(text="Second utterance.", start=3.0, end=4.0),
        ],
        language="en",
    )
    translation = FakeTranslation()
    service = _build(session_service, whisper, events, translation)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    service.start_stream(session.session_id)
    service.process_frame(session.session_id, _frame())
    await service.flush(session.session_id)

    # Gap 3.0 - 1.0 = 2.0s > 1.5s threshold: the previous bubble ends.
    assert len(translation.segments) == 2
    assert translation.silences == [session.session_id]
    service.end_stream(session.session_id)


@pytest.mark.asyncio
async def test_stopped_session_ignores_frames(session_service):
    events = FakeEvents()
    whisper = FakeWhisper(segments=[WhisperSegment(text="Hello.", start=0.0, end=1.0)])
    service = _build(session_service, whisper, events)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    service.start_stream(session.session_id)
    session_service.stop_session(session.session_id)

    service.process_frame(session.session_id, _frame())
    await service.flush(session.session_id)
    assert session.segments == []
    service.end_stream(session.session_id)


@pytest.mark.asyncio
async def test_process_frame_never_blocks_and_orders_chunks(session_service):
    """process_frame returns immediately; the worker transcribes in order."""
    events = FakeEvents()
    whisper = FakeWhisper(
        segments=[WhisperSegment(text="Hello.", start=0.0, end=1.0)],
        language="en",
    )
    service = _build(session_service, whisper, events)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    service.start_stream(session.session_id)

    # Two chunks queued synchronously (no awaits needed).
    service.process_frame(session.session_id, _frame())
    service.process_frame(session.session_id, _frame())

    assert len(session.segments) == 0  # nothing transcribed yet (async worker)
    await service.flush(session.session_id)
    assert len(session.segments) == 2
    assert [s.text for s in session.segments] == ["Hello.", "Hello."]
    assert len(whisper.calls) == 2
    service.end_stream(session.session_id)


@pytest.mark.asyncio
async def test_transcription_error_reported_and_session_keeps_running(session_service):
    """A Whisper failure goes to the error handler; the session survives."""
    events = FakeEvents()

    class ExplodingWhisper:
        def __init__(self) -> None:
            self.calls = 0

        def transcribe(self, audio: bytes, language: str | None):
            self.calls += 1
            if self.calls == 1:
                raise TranscriptionError()
            return [WhisperSegment(text="Recovered.", start=0.0, end=1.0)], "en"

    whisper = ExplodingWhisper()
    service = _build(session_service, whisper, events)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    service.start_stream(session.session_id)
    reported: list[Exception] = []

    async def handler(_session_id: str, exc: Exception) -> None:
        reported.append(exc)

    service.set_error_handler(session.session_id, handler)
    service.process_frame(session.session_id, _frame())
    await service.flush(session.session_id)
    assert len(reported) == 1
    assert isinstance(reported[0], TranscriptionError)

    # A later chunk still transcribes: the session kept running.
    service.process_frame(session.session_id, _frame())
    await service.flush(session.session_id)
    assert session.segments[0].text == "Recovered."
    assert session.status == "active"
    service.end_stream(session.session_id)


@pytest.mark.asyncio
async def test_end_stream_cancels_worker_without_error(session_service):
    events = FakeEvents()
    whisper = FakeWhisper(
        segments=[WhisperSegment(text="Hello.", start=0.0, end=1.0)]
    )
    service = _build(session_service, whisper, events)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    service.start_stream(session.session_id)
    service.process_frame(session.session_id, _frame())
    await service.flush(session.session_id)
    service.end_stream(session.session_id)
    # No error: stream state dropped and the worker was cancelled.
    assert session.session_id not in service._streams
