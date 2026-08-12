"""Domain models for SpeakAssist.

Definitions per docs/backend/BACKEND.md:

- ``Session`` = An active interview assistance run, from start to stop.
- ``TranscriptSegment`` = A transcribed audio segment of a session.
- ``Question`` = A transcribed segment classified as an interviewer question.
- ``SuggestedAnswer`` = The response generated for a question (3 to 5 key points).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

SESSION_STATUS_ACTIVE = "active"
SESSION_STATUS_ENDED = "ended"

# Speaker roles and translation modes (docs/backend/BUSINESS_RULES.md).
SPEAKER_INTERVIEWER = "interviewer"
SPEAKER_USER = "user"
TRANSLATION_MODE_LATEST = "latest"
TRANSLATION_MODE_ALL = "all"


def _utcnow() -> datetime:
    return datetime.now(UTC)


def new_session_id() -> str:
    return str(uuid.uuid4())


@dataclass
class TranscriptSegment:
    """A single Whisper transcription result.

    ``translated_text`` holds the Spanish translation of the whole speaker
    bubble this segment belongs to. It is stored on the LAST segment of the
    bubble (the same one the ``segment_translated`` event is keyed on), so the
    Markdown export can render the chat log with original + translation.
    """

    segment_id: int
    text: str
    language: str
    start_time: float
    end_time: float
    speaker: str = SPEAKER_INTERVIEWER
    translated_text: str | None = None


@dataclass
class SuggestedAnswer:
    """The generated answer for a question.

    One context-aware suggested answer (``answer``) in the interview language
    plus its Spanish translation (``translated_answer``). The question's own
    Spanish translation is ``translated_text``.
    """

    question_id: int
    translated_text: str
    answer: str
    translated_answer: str


@dataclass
class Question:
    """A transcribed segment classified as an interviewer question."""

    question_id: int
    text: str
    language: str
    # Source transcript segment (internal; used by the speaker toggle to
    # avoid re-registering the same interviewer intervention).
    segment_id: int | None = None
    suggested_answer: SuggestedAnswer | None = None


@dataclass
class ConversationBubble:
    """A speaker turn: consecutive transcript segments of the same speaker.

    This is the translation unit (docs/backend/BUSINESS_RULES.md) and the
    rendering unit of the Markdown export chat log. ``translated_text`` is the
    Spanish translation of the WHOLE bubble, persisted on its LAST segment
    (the same id the ``segment_translated`` event is keyed on); it is ``None``
    when the bubble is in Spanish or was never translated.
    """

    speaker: str
    texts: list[str]
    start_time: float
    end_time: float
    language: str
    first_segment_id: int
    last_segment_id: int
    translated_text: str | None = None

    @property
    def text(self) -> str:
        """The whole bubble text (segments joined with a single space)."""
        return " ".join(self.texts)


def _bubble_from_segment(segment: TranscriptSegment) -> ConversationBubble:
    return ConversationBubble(
        speaker=segment.speaker,
        texts=[segment.text],
        start_time=segment.start_time,
        end_time=segment.end_time,
        language=segment.language,
        first_segment_id=segment.segment_id,
        last_segment_id=segment.segment_id,
        translated_text=segment.translated_text,
    )


def group_conversation_bubbles(
    segments: list[TranscriptSegment],
    pause_threshold_seconds: float | None = None,
) -> list[ConversationBubble]:
    """Group consecutive same-speaker segments into speaker-turn bubbles.

    A bubble's translation is always the one persisted on its LAST segment,
    matching the ``segment_translated`` contract; a later segment without a
    translation means the bubble has none (no stale partial translations).

    When ``pause_threshold_seconds`` is provided, a gap longer than the
    threshold between two consecutive segments ends the current bubble and
    starts a new one even for the same speaker. This mirrors the live pause
    split the transcription service applies (``PAUSE_QUESTION_THRESHOLD_MS``)
    and the chat overlay, so the exported chat log renders the same bubbles
    the user saw during the session.
    """
    bubbles: list[ConversationBubble] = []
    for segment in segments:
        if bubbles and bubbles[-1].speaker == segment.speaker:
            bubble = bubbles[-1]
            gap = segment.start_time - bubble.end_time
            if pause_threshold_seconds is not None and gap > pause_threshold_seconds:
                bubbles.append(_bubble_from_segment(segment))
                continue
            bubble.texts.append(segment.text)
            bubble.end_time = segment.end_time
            bubble.language = segment.language
            bubble.last_segment_id = segment.segment_id
            bubble.translated_text = segment.translated_text
        else:
            bubbles.append(_bubble_from_segment(segment))
    return bubbles


@dataclass
class Session:
    """In-memory session state. Sessions are transient; no persistence."""

    session_id: str = field(default_factory=new_session_id)
    status: str = SESSION_STATUS_ACTIVE
    start_time: datetime = field(default_factory=_utcnow)
    end_time: datetime | None = None
    # Interview language override (None = auto-detect from first transcript).
    language: str | None = None
    # CEFR level (a1..c2) at which suggested answers are written; None = no constraint.
    answer_level: str | None = None
    model: str = ""
    pre_session_context: str = ""
    segments: list[TranscriptSegment] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)
    audio_ws_connected: bool = False
    # Current speaker role: segments are tagged with it at ingest time.
    speaker_mode: str = SPEAKER_INTERVIEWER
    # Real-time translation strategy ("latest" | "all"). Default: translate
    # every segment so the whole transcript ends up translated.
    translation_mode: str = TRANSLATION_MODE_ALL

    @property
    def effective_language(self) -> str:
        """Concrete interview language: override or empty while undetected."""
        return self.language or ""

    def next_segment_id(self) -> int:
        return len(self.segments) + 1

    def next_question_id(self) -> int:
        return len(self.questions) + 1

    def to_status(self) -> dict:
        """SessionStatusResponse-compatible status payload."""
        end_time = self.end_time.isoformat().replace("+00:00", "Z") if self.end_time else None
        return {
            "session_id": self.session_id,
            "status": self.status,
            "start_time": self.start_time.isoformat().replace("+00:00", "Z"),
            "end_time": end_time,
            "language": self.effective_language,
            "model": self.model,
            "question_count": len(self.questions),
            "segment_count": len(self.segments),
        }
