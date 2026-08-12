"""Unit tests for the question detector (docs/backend/BUSINESS_RULES.md).

``question_detector`` requires 100% coverage (docs/backend/TESTING.md).
"""

from __future__ import annotations

import pytest

from speakassist.application.question_detector import QuestionDetector, pause_ms_between
from speakassist.domain.models import TranscriptSegment


def _segment(text: str) -> TranscriptSegment:
    return TranscriptSegment(
        segment_id=1, text=text, language="en", start_time=0.0, end_time=3.0
    )


@pytest.fixture()
def detector() -> QuestionDetector:
    return QuestionDetector(pause_threshold_ms=1500, min_question_length=2)


def test_pause_ms_between():
    assert pause_ms_between(3.0, 5.0) == 2000.0
    assert pause_ms_between(3.0, 3.0) == 0.0


def test_qualifies_as_pause_threshold(detector):
    assert detector.qualifies_as_pause(1500)
    assert detector.qualifies_as_pause(2000)
    assert not detector.qualifies_as_pause(1499)
    assert not detector.qualifies_as_pause(0)


def test_has_minimum_length(detector):
    assert detector.has_minimum_length("two words")
    assert not detector.has_minimum_length("one")


def test_classify_requires_pause(detector):
    segment = _segment("Tell me about yourself")
    assert not detector.classify(segment, pause_ms=None)
    assert not detector.classify(segment, pause_ms=1000)
    assert detector.classify(segment, pause_ms=1500)


def test_classify_rejects_below_minimum_length(detector):
    segment = _segment("hello")
    assert not detector.classify(segment, pause_ms=2000)


def test_classify_accepts_question_after_pause(detector):
    segment = _segment("Tell me about your experience")
    assert detector.classify(segment, pause_ms=3000)


def test_properties_exposed(detector):
    assert detector.pause_threshold_ms == 1500
    assert detector.min_question_length == 2
