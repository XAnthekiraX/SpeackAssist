"""Unit tests for domain models and event payloads."""

from __future__ import annotations

from speakassist.domain.events import (
    EVENT_SUGGESTION_READY,
    SegmentTranslatedEvent,
    SuggestionReadyEvent,
    TranscriptSegmentEvent,
    with_event_type,
)
from speakassist.domain.models import (
    SPEAKER_INTERVIEWER,
    SPEAKER_USER,
    TRANSLATION_MODE_ALL,
    Session,
    TranscriptSegment,
    group_conversation_bubbles,
)


def test_session_defaults():
    session = Session(model="qwen2.5:7b", pre_session_context="ctx")
    assert session.status == "active"
    assert session.end_time is None
    assert session.language is None
    assert session.segments == []
    assert session.questions == []
    assert session.audio_ws_connected is False
    assert session.speaker_mode == SPEAKER_INTERVIEWER
    # Default: every segment is translated so the whole transcript ends up translated.
    assert session.translation_mode == TRANSLATION_MODE_ALL


def test_effective_language_empty_when_auto():
    assert Session().effective_language == ""


def test_effective_language_override():
    assert Session(language="en").effective_language == "en"


def test_group_conversation_bubbles_groups_by_speaker():
    segments = [
        # A mid-bubble translation (segment 1) is superseded by the LAST
        # segment (segment 2, no translation) -> bubble has none.
        TranscriptSegment(1, "Tell me", "en", 0.0, 1.0, SPEAKER_INTERVIEWER, "Cuéntame sobre ti"),
        TranscriptSegment(2, "about yourself", "en", 1.0, 2.0, SPEAKER_INTERVIEWER),
        TranscriptSegment(3, "I am Ana", "en", 3.0, 4.0, SPEAKER_USER),
        TranscriptSegment(4, "And your stack?", "en", 5.0, 6.0, SPEAKER_INTERVIEWER, "¿Y tu stack?"),
    ]
    bubbles = group_conversation_bubbles(segments)
    assert len(bubbles) == 3
    # Bubble 1 groups both interviewer segments; the translation is the LAST
    # segment's (None here, since segment 2 has none).
    assert bubbles[0].speaker == SPEAKER_INTERVIEWER
    assert bubbles[0].text == "Tell me about yourself"
    assert bubbles[0].first_segment_id == 1
    assert bubbles[0].last_segment_id == 2
    assert bubbles[0].translated_text is None
    # Bubble 2 is the user turn.
    assert bubbles[1].speaker == SPEAKER_USER
    assert bubbles[1].text == "I am Ana"
    assert bubbles[1].start_time == 3.0
    assert bubbles[1].end_time == 4.0
    # Bubble 3 is a new interviewer turn with its own translation.
    assert bubbles[2].speaker == SPEAKER_INTERVIEWER
    assert bubbles[2].text == "And your stack?"
    assert bubbles[2].translated_text == "¿Y tu stack?"


def test_group_conversation_bubbles_splits_same_speaker_on_pause():
    segments = [
        TranscriptSegment(1, "First question.", "en", 0.0, 5.0, SPEAKER_INTERVIEWER, "Primera pregunta."),
        # A gap of exactly the threshold (== 1.5 s) does NOT split: strictly >.
        TranscriptSegment(2, "At the threshold.", "en", 6.5, 7.0, SPEAKER_INTERVIEWER),
        # A 25 s gap (> threshold) starts a new bubble despite the same speaker.
        TranscriptSegment(3, "Second question.", "en", 32.0, 35.0, SPEAKER_INTERVIEWER, "Segunda pregunta."),
        # A 1 s gap (<= threshold) joins the previous bubble.
        TranscriptSegment(4, "And third?", "en", 36.0, 40.0, SPEAKER_INTERVIEWER),
    ]
    bubbles = group_conversation_bubbles(segments, pause_threshold_seconds=1.5)
    assert len(bubbles) == 2
    assert bubbles[0].text == "First question. At the threshold."
    assert bubbles[0].start_time == 0.0
    assert bubbles[0].end_time == 7.0
    # The bubble translation is its LAST segment's: segment 2 has none, so the
    # first bubble renders original only despite segment 1's translation.
    assert bubbles[0].translated_text is None
    assert bubbles[1].text == "Second question. And third?"
    assert bubbles[1].start_time == 32.0
    assert bubbles[1].end_time == 40.0
    assert bubbles[1].translated_text is None


def test_group_conversation_bubbles_without_threshold_groups_by_speaker():
    segments = [
        TranscriptSegment(1, "First.", "en", 0.0, 5.0, SPEAKER_INTERVIEWER),
        TranscriptSegment(2, "Second.", "en", 30.0, 35.0, SPEAKER_INTERVIEWER),
    ]
    assert len(group_conversation_bubbles(segments)) == 1


def test_group_conversation_bubbles_empty():
    assert group_conversation_bubbles([]) == []


def test_next_ids_are_monotonic():
    session = Session()
    assert session.next_segment_id() == 1
    session.segments.append(
        TranscriptSegment(segment_id=1, text="hi", language="en", start_time=0.0, end_time=1.0)
    )
    assert session.next_segment_id() == 2
    assert session.next_question_id() == 1


def test_transcript_segment_defaults():
    segment = TranscriptSegment(
        segment_id=1, text="hi", language="en", start_time=0.0, end_time=1.0
    )
    assert segment.speaker == SPEAKER_INTERVIEWER
    # Bubble translations start absent; the translation service persists them.
    assert segment.translated_text is None


def test_to_status_payload():
    session = Session(model="qwen2.5:7b", language="en", pre_session_context="ctx")
    status = session.to_status()
    assert status["session_id"] == session.session_id
    assert status["status"] == "active"
    assert status["end_time"] is None
    assert status["language"] == "en"
    assert status["model"] == "qwen2.5:7b"
    assert status["question_count"] == 0
    assert status["segment_count"] == 0
    assert status["start_time"].endswith("Z")


def test_event_payload_shape():
    event = TranscriptSegmentEvent(
        session_id="s1",
        segment_id="1",
        text="Hello.",
        language="en",
        speaker=SPEAKER_INTERVIEWER,
        start_time=1.0,
        end_time=2.5,
    )
    payload = event.to_payload()
    assert payload == {
        "session_id": "s1",
        "segment_id": "1",
        "text": "Hello.",
        "language": "en",
        "speaker": "interviewer",
        "start_time": 1.0,
        "end_time": 2.5,
    }


def test_segment_translated_event_shape():
    event = SegmentTranslatedEvent(session_id="s1", segment_id="1", translated_text="Hola.")
    assert event.to_payload() == {
        "session_id": "s1",
        "segment_id": "1",
        "translated_text": "Hola.",
    }


def test_with_event_type_prefixes_discriminator():
    payload = SuggestionReadyEvent(
        session_id="s1",
        question_id="1",
        translated_text="t",
        answer="Solid experience.",
        translated_answer="Experiencia sólida.",
    ).to_payload()
    full = with_event_type(EVENT_SUGGESTION_READY, payload)
    assert full["event"] == "suggestion_ready"
    assert full["question_id"] == "1"
    assert full["answer"] == "Solid experience."
    assert full["translated_answer"] == "Experiencia sólida."
