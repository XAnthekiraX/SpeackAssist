"""Real-time bubble translation application service.

Module contract in docs/backend/MODULES.md:

- Translate a whole speaker-turn bubble (the current chat bubble) to Spanish.
- ``all`` mode (default): re-translate the accumulated bubble text as each
  new segment arrives, so the translation covers the whole result, not just
  the last fragment (latest-wins supersedes stale accumulations).
- ``latest`` mode: translate only the most recent bubble, and only once the
  turn ends (speaker toggle, silence, or a pause gap).
- Emit ``segment_translated`` keyed on the last segment id of the bubble.
- Skip bubbles already in Spanish.

Translation engine in docs/backend/INTEGRATIONS.md:

- Bubbles are translated through the Google Translate free web endpoint
  (``infrastructure/google_translate_client.py``), the same non-LLM engine
  used by ``translate-shell``/``trans`` — fast enough for real-time bubbles.
- The Whisper-detected source language is passed along when known; Google
  auto-detects otherwise.

Translation rules in docs/backend/BUSINESS_RULES.md:

- A segment already in Spanish (``language == "es"``) is skipped.
- A successful translation emits ``segment_translated`` with the last segment
  id of the bubble and the Spanish text, and persists the translation on that
  same segment (``TranscriptSegment.translated_text``) so the Markdown export
  renders the chat log with original + translation.
- A translation failure is logged at ``warning`` and emits no event; the
  session keeps running.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

from speakassist.domain.events import (
    EVENT_SEGMENT_TRANSLATED,
    SegmentTranslatedEvent,
    with_event_type,
)
from speakassist.domain.models import (
    SESSION_STATUS_ACTIVE,
    TRANSLATION_MODE_ALL,
    TRANSLATION_MODE_LATEST,
)
from speakassist.logging.json_formatter import EVENT_INTERNAL_ERROR

logger = logging.getLogger("speakassist.application.translation")


@dataclass(frozen=True)
class _TranslationItem:
    """A queued bubble translation (latest-wins by ``segment_id``)."""

    segment_id: int
    text: str
    source_language: str | None = None


@dataclass
class _Turn:
    """The current speaker turn (bubble) being accumulated."""

    speaker: str = ""
    language: str = ""
    text: list[str] = field(default_factory=list)
    last_segment_id: int | None = None


class TranslationService:
    """Translates whole speaker-turn bubbles to Spanish.

    One serialized worker per session consumes a queue of bubble translations.
    Items are keyed on a monotonically increasing segment id and superseded
    (latest-wins): in ``all`` mode a newer accumulated text replaces an older
    one; in ``latest`` mode a newer finished turn replaces an older one, so
    only the most recent bubble is ever translated.
    """

    def __init__(self, session_service, translation_client: Any, events: Any) -> None:
        self._session_service = session_service
        self._translator = translation_client
        self._events = events
        self._queues: dict[str, asyncio.Queue[_TranslationItem]] = {}
        self._latest: dict[str, int] = {}
        self._tasks: dict[str, asyncio.Task] = {}
        self._turns: dict[str, _Turn] = {}
        self._busy: dict[str, bool] = {}

    def start_session(self, session_id: str) -> None:
        """Initialize the per-session queue (audio connection opened)."""
        self._queues.setdefault(session_id, asyncio.Queue())

    def end_session(self, session_id: str) -> None:
        """Cancel the worker and drop the per-session translation state."""
        task = self._tasks.pop(session_id, None)
        if task is not None:
            task.cancel()
        self._queues.pop(session_id, None)
        self._latest.pop(session_id, None)
        self._turns.pop(session_id, None)
        self._busy.pop(session_id, None)

    def on_new_segment(self, session_id: str, segment_id: int, text: str, language: str, speaker: str) -> None:
        """Track a transcribed segment and translate the bubble in ``all`` mode.

        A segment whose speaker differs from the current turn (or that opens a
        new turn after silence) ends the previous bubble first.
        """
        turn = self._turns.get(session_id)
        if turn is None:
            turn = _Turn(speaker=speaker, language=language)
            self._turns[session_id] = turn
        elif turn.speaker != speaker or turn.last_segment_id is None:
            # New speaker, or the previous turn was finalized by silence and a
            # fresh segment starts a new bubble.
            self._finalize_turn(session_id)
            turn.speaker = speaker
            turn.language = language
            turn.text = []
        else:
            turn.language = language
        turn.last_segment_id = segment_id
        turn.text.append(text)
        session = self._session_service.get_session(session_id)
        if session.translation_mode == TRANSLATION_MODE_ALL and language != "es":
            self._enqueue(session_id, segment_id, " ".join(turn.text), language)

    def on_silence(self, session_id: str) -> None:
        """A silent chunk (or a pause gap) ends the current bubble."""
        self._finalize_turn(session_id)

    def on_turn_end(self, session_id: str) -> None:
        """Explicit turn end (speaker toggle). Ends the current bubble."""
        self._finalize_turn(session_id)

    def _finalize_turn(self, session_id: str) -> None:
        """Close the current bubble; in ``latest`` mode queue its translation."""
        turn = self._turns.get(session_id)
        if turn is None or turn.last_segment_id is None:
            return
        text = " ".join(turn.text).strip()
        session = self._session_service.get_session(session_id)
        if text and session.translation_mode == TRANSLATION_MODE_LATEST:
            self._enqueue(session_id, turn.last_segment_id, text, turn.language)
        turn.text = []
        turn.last_segment_id = None

    async def wait_idle(self, session_id: str, timeout_seconds: float = 5.0) -> None:
        """Await the translation worker draining the queue (bounded).

        Called before session teardown so a just-finalized bubble (``latest``
        mode) is translated and persisted instead of being cancelled with the
        worker. No-op when nothing is queued. Uses a short polling loop so the
        event loop keeps running the worker while waiting.
        """
        queue = self._queues.get(session_id)
        if queue is None:
            return
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_seconds if timeout_seconds > 0 else None
        while (not queue.empty() or self._busy.get(session_id, False)) and (
            deadline is None or loop.time() < deadline
        ):
            await asyncio.sleep(0.005)
        if not queue.empty() or self._busy.get(session_id, False):
            logger.warning(
                "Translation drain timed out before session teardown; "
                "the last bubble translation may be missing from the export",
                extra={"event": EVENT_INTERNAL_ERROR, "session_id": session_id},
            )

    def _enqueue(self, session_id: str, segment_id: int, text: str, source_language: str | None) -> None:
        queue = self._queues.get(session_id)
        if queue is None:
            return
        self._latest[session_id] = segment_id
        queue.put_nowait(_TranslationItem(segment_id=segment_id, text=text, source_language=source_language))
        if session_id not in self._tasks:
            self._tasks[session_id] = asyncio.create_task(self._worker(session_id))

    async def _worker(self, session_id: str) -> None:
        """Serialized per-session consumer: one translation call at a time."""
        queue = self._queues.get(session_id)
        if queue is None:
            return
        while True:
            item = await queue.get()
            self._busy[session_id] = True
            try:
                if self._latest.get(session_id) != item.segment_id:
                    # Superseded by a newer accumulation (latest-wins).
                    continue
                session = self._session_service.get_session(session_id)
                if session.status != SESSION_STATUS_ACTIVE:
                    continue
                await self._translate(session_id, item)
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 - failure must not kill the session
                # A translation failure must not kill the session; it is
                # logged at warning and emits no event (BUSINESS_RULES.md).
                logger.warning(
                    "Bubble translation failed",
                    extra={
                        "event": EVENT_INTERNAL_ERROR,
                        "session_id": session_id,
                        "extra": {"segment_id": item.segment_id},
                    },
                )
            finally:
                queue.task_done()
                self._busy[session_id] = False

    async def _translate(self, session_id: str, item: _TranslationItem) -> None:
        translated = await self._translator.translate(
            item.text,
            target_language="es",
            source_language=item.source_language,
        )
        if not translated:
            return
        # Persist the translation on the last segment of the bubble so the
        # Markdown export can render the chat log with original + translation
        # (docs/backend/BUSINESS_RULES.md).
        session = self._session_service.get_session(session_id)
        for segment in session.segments:
            if segment.segment_id == item.segment_id:
                segment.translated_text = translated
                break
        payload = with_event_type(
            EVENT_SEGMENT_TRANSLATED,
            SegmentTranslatedEvent(
                session_id=session_id,
                segment_id=str(item.segment_id),
                translated_text=translated,
            ).to_payload(),
        )
        self._events.emit(session_id, payload)
