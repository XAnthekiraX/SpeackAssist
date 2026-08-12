"""Question detection application service.

Module contract in docs/backend/MODULES.md:

- Classify a paused transcript segment as a question candidate.

Detection rules in docs/backend/BUSINESS_RULES.md:

- A detected question requires a speech segment followed by a Pause.
- ``PAUSE_QUESTION_THRESHOLD_MS`` (default 1500) is the silence that ends a
  potential question segment.
- ``MIN_QUESTION_LENGTH`` (default 2) is the minimum words for a question
  candidate. A candidate below it MUST NOT be emitted.
- Question ids are monotonic integers starting at 1 (assigned by the caller).
"""

from __future__ import annotations

from speakassist.domain.models import TranscriptSegment


def pause_ms_between(previous_end: float, next_start: float) -> float:
    """Silence duration between two transcript segments, in milliseconds."""
    return (next_start - previous_end) * 1000.0


class QuestionDetector:
    """Pure classifier: decides whether a paused segment is a question."""

    def __init__(self, pause_threshold_ms: int, min_question_length: int) -> None:
        self._pause_threshold_ms = pause_threshold_ms
        self._min_question_length = min_question_length

    @property
    def pause_threshold_ms(self) -> int:
        return self._pause_threshold_ms

    @property
    def min_question_length(self) -> int:
        return self._min_question_length

    def qualifies_as_pause(self, pause_ms: float) -> bool:
        """True when the silence after a segment is long enough."""
        return pause_ms >= self._pause_threshold_ms

    def has_minimum_length(self, text: str) -> bool:
        """True when the segment text has at least the minimum word count."""
        return len(text.split()) >= self._min_question_length

    def classify(self, segment: TranscriptSegment, pause_ms: float | None) -> bool:
        """Classify a paused transcript segment as a question candidate.

        ``pause_ms`` is the silence observed after the segment; ``None`` when
        unknown. A candidate below ``MIN_QUESTION_LENGTH`` is never emitted.
        """
        if pause_ms is None:
            return False
        if not self.qualifies_as_pause(pause_ms):
            return False
        return self.has_minimum_length(segment.text)
