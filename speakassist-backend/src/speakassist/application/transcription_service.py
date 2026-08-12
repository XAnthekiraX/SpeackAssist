"""Transcription application service.

Module contract in docs/backend/MODULES.md:

- Accept an audio WebSocket connection (through the route layer).
- Buffer PCM 16-bit mono 16 kHz audio.
- Send audio chunks to the Whisper engine in sequence.
- Transcribe segments with faster-whisper on CPU.
- Detect the interview language from the first transcript segment.
- Append each transcript segment to the active session.
- Tag each segment with the current speaker role (``interviewer``/``user``).
- Hand segments to the Translation module.

Audio/transcription rules in docs/backend/BUSINESS_RULES.md:

- Frames MUST be processed in reception order.
- The interview language is set from the first transcript segment when the
  override is ``None``; the override is disabled after the first transcript.
- Pause-based question detection is disabled; the ``QuestionDetector`` is
  NOT invoked by this pipeline (speaker toggle drives question detection).

Streaming model:

- ``process_frame`` only buffers audio and queues whole chunks; it never
  blocks on Whisper. A single ordered worker per session consumes the queue
  and transcribes chunks sequentially, so the audio WebSocket receive loop
  keeps draining frames even when the model is slow (no backpressure, no
  capturer timeouts, no spurious session stops).
- Transcription failures are reported through the per-session error handler
  (wired by the route) and the session keeps running.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from speakassist.application.translation_service import TranslationService
from speakassist.domain.events import (
    EVENT_TRANSCRIPT_SEGMENT,
    TranscriptSegmentEvent,
    with_event_type,
)
from speakassist.domain.models import (
    SESSION_STATUS_ACTIVE,
    Session,
    TranscriptSegment,
)
from speakassist.infrastructure.whisper_engine import (
    CHANNELS,
    SAMPLE_RATE,
    SAMPLE_WIDTH,
    WhisperEngine,
)
from speakassist.logging.json_formatter import (
    EVENT_INTERNAL_ERROR,
    EVENT_SEGMENT_TRANSCRIBED,
)

logger = logging.getLogger("speakassist.application.transcription")

# ~2 seconds of PCM 16-bit mono 16 kHz per Whisper chunk.
CHUNK_BYTES = SAMPLE_RATE * SAMPLE_WIDTH * CHANNELS * 2
# Whisper segment timestamps are relative to the chunk; CHUNK_SECONDS is the
# session-time offset added per consumed chunk so pauses measured across chunk
# boundaries stay correct (docs/backend/BUSINESS_RULES.md "speech segment
# followed by a Pause").
CHUNK_SECONDS = CHUNK_BYTES / (SAMPLE_RATE * SAMPLE_WIDTH * CHANNELS)

# A pending chunk plus its session-time offset and the speaker active when the
# chunk's audio was RECEIVED (not when it is transcribed).
_Chunk = tuple[bytes, float, str]

# Async callback invoked on transcription failure: (session_id, exception).
ErrorHandler = Callable[[str, Exception], Awaitable[None]]


def _consume_frame_tags(frame_tags: list[tuple[int, str]], byte_count: int) -> str | None:
    """Pop the frame tags covering ``byte_count`` buffered bytes.

    Returns the speaker of the FIRST frame in the range: the speaker that was
    active when the chunk's audio was received. A frame straddling the chunk
    boundary keeps its remainder tagged for the next chunk.
    """
    remaining = byte_count
    first_speaker: str | None = None
    while remaining > 0 and frame_tags:
        length, speaker = frame_tags[0]
        if first_speaker is None:
            first_speaker = speaker
        if length <= remaining:
            remaining -= length
            frame_tags.pop(0)
        else:
            frame_tags[0] = (length - remaining, speaker)
            remaining = 0
    return first_speaker


@dataclass
class _StreamState:
    buffer: bytearray = field(default_factory=bytearray)
    # (frame_length, speaker) per received frame, so chunks are tagged with
    # the speaker active at RECEIPT time even when transcribed later (the
    # speaker toggle must not relabel audio captured before it).
    frame_tags: list[tuple[int, str]] = field(default_factory=list)
    elapsed_seconds: float = 0.0
    queue: asyncio.Queue[_Chunk] = field(default_factory=asyncio.Queue)
    task: asyncio.Task | None = None
    busy: bool = False


class TranscriptionService:
    """Orchestrates audio buffering and sequential Whisper transcription."""

    def __init__(
        self,
        session_service,
        whisper_engine: WhisperEngine,
        translation_service: TranslationService,
        events: Any,
        pause_threshold_seconds: float = 1.5,
    ) -> None:
        self._session_service = session_service
        self._whisper = whisper_engine
        self._translation = translation_service
        self._events = events
        self._pause_threshold_seconds = pause_threshold_seconds
        self._streams: dict[str, _StreamState] = {}
        self._error_handlers: dict[str, ErrorHandler] = {}

    def start_stream(self, session_id: str) -> None:
        """Initialize buffering state and the ordered worker for a session."""
        state = _StreamState()
        self._streams[session_id] = state
        state.task = asyncio.create_task(self._worker(session_id))
        self._translation.start_session(session_id)

    def end_stream(self, session_id: str) -> None:
        """Drop the per-session stream state (audio connection closed)."""
        state = self._streams.pop(session_id, None)
        if state is None:
            return
        if state.task is not None:
            state.task.cancel()
        self._error_handlers.pop(session_id, None)
        self._translation.end_session(session_id)

    def set_error_handler(self, session_id: str, handler: ErrorHandler) -> None:
        """Register the route callback invoked when a chunk fails to transcribe."""
        self._error_handlers[session_id] = handler

    def process_frame(self, session_id: str, frame: bytes) -> None:
        """Buffer a PCM frame and queue whole chunks for the worker.

        Never awaits Whisper: the WebSocket receive loop stays unblocked so
        the capturer cannot stall, time out, and kill the session.

        Each frame is tagged with the speaker active when it was RECEIVED, so
        audio captured before a speaker toggle keeps its original speaker even
        when Whisper transcribes it afterwards (BUSINESS_RULES.md).
        """
        state = self._streams.get(session_id)
        if state is None:
            return
        speaker = self._session_service.get_session(session_id).speaker_mode
        state.buffer.extend(frame)
        state.frame_tags.append((len(frame), speaker))
        while len(state.buffer) >= CHUNK_BYTES:
            chunk = bytes(state.buffer[:CHUNK_BYTES])
            del state.buffer[:CHUNK_BYTES]
            offset_seconds = state.elapsed_seconds
            state.elapsed_seconds += CHUNK_SECONDS
            chunk_speaker = _consume_frame_tags(state.frame_tags, CHUNK_BYTES)
            # Defensive: tags always cover the buffer; fall back to the mode
            # active when the chunk was cut if they somehow do not.
            if chunk_speaker is None:
                chunk_speaker = speaker
            state.queue.put_nowait((chunk, offset_seconds, chunk_speaker))

    async def _worker(self, session_id: str) -> None:
        """Single ordered consumer per session: one chunk at a time."""
        state = self._streams.get(session_id)
        if state is None:
            return
        while True:
            chunk, offset_seconds, speaker = await state.queue.get()
            state.busy = True
            try:
                await self._transcribe_chunk(session_id, chunk, offset_seconds, speaker)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                # A processing failure (e.g. Whisper TRANSCRIPTION_ERROR)
                # must NOT stop the session: report it and keep the audio
                # channel open (BUSINESS_RULES.md "On any generation
                # failure, emit suggestion_failed and continue.").
                logger.exception(
                    "Audio chunk transcription failed",
                    extra={"event": EVENT_INTERNAL_ERROR, "session_id": session_id},
                )
                handler = self._error_handlers.get(session_id)
                if handler is not None:
                    await handler(session_id, exc)
            finally:
                state.busy = False
                state.queue.task_done()

    async def flush(self, session_id: str, timeout_seconds: float = 0.0) -> None:
        """Wait until all queued chunks are transcribed (tests and turn bounds).

        The speaker-toggle and stop routes flush before finalizing/stopping so
        audio received up to that moment is ingested with its receipt-time
        speaker; ``timeout_seconds`` caps the wait when audio keeps arriving.
        """
        state = self._streams.get(session_id)
        if state is None:
            return
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_seconds if timeout_seconds > 0 else None
        while (not state.queue.empty() or state.busy) and (
            deadline is None or loop.time() < deadline
        ):
            await asyncio.sleep(0.005)

    async def _transcribe_chunk(
        self,
        session_id: str,
        chunk: bytes,
        offset_seconds: float,
        speaker: str,
    ) -> None:
        session = self._session_service.get_session(session_id)
        if session.status != SESSION_STATUS_ACTIVE:
            # A session stop prevents further audio ingestion.
            return
        # language override: None auto-detects from the first segment.
        segments, detected_language = await asyncio.to_thread(
            self._whisper.transcribe, chunk, session.language
        )
        if not segments:
            # A chunk with no speech ends the current bubble (silence).
            self._translation.on_silence(session.session_id)
            return
        # The override is disabled after the first transcript.
        if session.language is None and detected_language:
            session.language = detected_language
        for raw in segments:
            # Whisper reports segment times relative to the chunk; shift them
            # to session time so pauses are measured across chunk boundaries.
            # The segment keeps the speaker tagged when the audio was received.
            self._ingest_segment(
                session,
                raw,
                detected_language,
                offset_seconds + raw.start,
                offset_seconds + raw.end,
                speaker,
            )

    def _ingest_segment(
        self,
        session: Session,
        raw,
        detected_language: str,
        start_time: float,
        end_time: float,
        speaker: str,
    ) -> None:
        segment = TranscriptSegment(
            segment_id=session.next_segment_id(),
            text=raw.text,
            language=detected_language,
            start_time=start_time,
            end_time=end_time,
            speaker=speaker,
        )
        # A pause between utterances longer than the threshold ends the
        # previous bubble even when no silent chunk separates them.
        if session.segments and start_time - session.segments[-1].end_time > self._pause_threshold_seconds:
            self._translation.on_silence(session.session_id)
        session.segments.append(segment)
        logger.debug(
            "Segment transcribed",
            extra={
                "event": EVENT_SEGMENT_TRANSCRIBED,
                "session_id": session.session_id,
                "extra": {
                    "segment_id": segment.segment_id,
                    "language": segment.language,
                    "speaker": segment.speaker,
                },
            },
        )
        payload = with_event_type(
            EVENT_TRANSCRIPT_SEGMENT,
            TranscriptSegmentEvent(
                session_id=session.session_id,
                segment_id=str(segment.segment_id),
                text=segment.text,
                language=segment.language,
                speaker=segment.speaker,
                start_time=segment.start_time,
                end_time=segment.end_time,
            ).to_payload(),
        )
        self._events.emit(session.session_id, payload)
        # Real-time bubble translation hand-off (docs/backend/BUSINESS_RULES.md):
        # the whole bubble (speaker turn) is the translation unit.
        self._translation.on_new_segment(
            session.session_id,
            segment.segment_id,
            segment.text,
            segment.language,
            segment.speaker,
        )
