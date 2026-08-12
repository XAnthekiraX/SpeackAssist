"""Unit tests for the assistant service (docs/backend/BUSINESS_RULES.md)."""

from __future__ import annotations

import asyncio

import pytest

from speakassist.application.assistant_service import (
    AssistantService,
    parse_model_output,
)
from speakassist.application.session_service import SessionService
from speakassist.domain.errors import AnswerParseError
from speakassist.domain.models import (
    SPEAKER_INTERVIEWER,
    SPEAKER_USER,
    Question,
    TranscriptSegment,
)


class FakeEvents:
    def __init__(self) -> None:
        self.emitted: list[dict] = []

    def emit(self, session_id: str, payload: dict) -> None:
        self.emitted.append(payload)


class FakeOllama:
    def __init__(self, output: str | None = None, error: Exception | None = None) -> None:
        self.output = output
        self.error = error
        self.calls: list[tuple[str, str]] = []

    async def generate(self, model: str, prompt: str) -> str:
        self.calls.append((model, prompt))
        if self.error is not None:
            raise self.error
        assert self.output is not None
        return self.output


VALID_OUTPUT = """TRANSLATION: Cuéntame sobre tu experiencia con Node.js.
ANSWER: I have five years of experience building Node.js backends with REST APIs and NestJS.
ANSWER TRANSLATION: Tengo cinco años de experiencia construyendo backends de Node.js con APIs REST y NestJS."""


@pytest.fixture()
def session_service() -> SessionService:
    return SessionService()


@pytest.fixture()
def events() -> FakeEvents:
    return FakeEvents()


def _service(session_service, events, ollama, max_context=5) -> AssistantService:
    return AssistantService(
        session_service=session_service,
        ollama_client=ollama,
        max_context_questions=max_context,
        events=events,
    )


def _append_segments(session, texts: list[tuple[str, str]]) -> None:
    """Append segments as (speaker, text) pairs with increasing ids/times."""
    for index, (speaker, text) in enumerate(texts, start=1):
        session.segments.append(
            TranscriptSegment(
                segment_id=index,
                text=text,
                language="en",
                start_time=float(index),
                end_time=float(index) + 0.5,
                speaker=speaker,
            )
        )


@pytest.mark.asyncio
async def test_generate_stores_answer_and_emits_ready(session_service, events):
    ollama = FakeOllama(output=VALID_OUTPUT)
    service = _service(session_service, events, ollama)
    session = session_service.create_session("Backend context.", "en", "qwen2.5:7b")
    question = Question(question_id=1, text="Tell me about Node.js.", language="en")
    session.questions.append(question)

    await service.generate_for_question(session.session_id, 1)

    answer = session.questions[0].suggested_answer
    assert answer is not None
    assert answer.translated_text == "Cuéntame sobre tu experiencia con Node.js."
    assert answer.answer == (
        "I have five years of experience building Node.js backends with REST APIs and NestJS."
    )
    assert answer.translated_answer == (
        "Tengo cinco años de experiencia construyendo backends de Node.js con APIs REST y NestJS."
    )
    ready = events.emitted[-1]
    assert ready["event"] == "suggestion_ready"
    assert ready["question_id"] == "1"
    assert ready["answer"] == answer.answer
    assert ready["translated_answer"] == answer.translated_answer


@pytest.mark.asyncio
async def test_repeated_generation_emits_question_already_answered(session_service, events):
    ollama = FakeOllama(output=VALID_OUTPUT)
    service = _service(session_service, events, ollama)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    session.questions.append(Question(question_id=1, text="Q?", language="en"))
    await service.generate_for_question(session.session_id, 1)
    await service.generate_for_question(session.session_id, 1)

    assert len(ollama.calls) == 1  # generation ran exactly once
    assert events.emitted[-1]["event"] == "error"
    assert events.emitted[-1]["code"] == "QUESTION_ALREADY_ANSWERED"


@pytest.mark.asyncio
async def test_generation_failure_emits_suggestion_failed(session_service, events):
    from speakassist.domain.errors import OllamaUnavailableError

    ollama = FakeOllama(error=OllamaUnavailableError())
    service = _service(session_service, events, ollama)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    session.questions.append(Question(question_id=1, text="Q?", language="en"))

    await service.generate_for_question(session.session_id, 1)

    failed = events.emitted[-1]
    assert failed["event"] == "suggestion_failed"
    assert failed["error_code"] == "OLLAMA_UNAVAILABLE"
    assert session.questions[0].suggested_answer is None


@pytest.mark.asyncio
async def test_parse_failure_retries_once_then_succeeds(session_service, events):
    class FlakyOutputOllama:
        def __init__(self) -> None:
            self.calls = 0

        async def generate(self, model: str, prompt: str) -> str:
            self.calls += 1
            if self.calls == 1:
                return "Respuesta sin estructura alguna"
            return VALID_OUTPUT

    service = _service(session_service, events, FlakyOutputOllama())
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    session.questions.append(Question(question_id=1, text="Q?", language="en"))

    await service.generate_for_question(session.session_id, 1)

    assert session.questions[0].suggested_answer is not None
    assert events.emitted[-1]["event"] == "suggestion_ready"


@pytest.mark.asyncio
async def test_parse_failure_retries_once_then_emits_suggestion_failed(session_service, events):
    class AlwaysBadOllama:
        async def generate(self, model: str, prompt: str) -> str:
            return "Respuesta sin estructura alguna"

    service = _service(session_service, events, AlwaysBadOllama())
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    session.questions.append(Question(question_id=1, text="Q?", language="en"))

    await service.generate_for_question(session.session_id, 1)

    failed = events.emitted[-1]
    assert failed["event"] == "suggestion_failed"
    assert failed["error_code"] == "ANSWER_PARSE_ERROR"
    assert session.questions[0].suggested_answer is None


@pytest.mark.asyncio
async def test_unexpected_generation_failure_emits_suggestion_failed(session_service, events):
    class ExplodingOllama:
        async def generate(self, model: str, prompt: str) -> str:
            raise RuntimeError("boom")

    service = _service(session_service, events, ExplodingOllama())
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    session.questions.append(Question(question_id=1, text="Q?", language="en"))

    await service.generate_for_question(session.session_id, 1)

    failed = events.emitted[-1]
    assert failed["event"] == "suggestion_failed"
    assert failed["error_code"] == "INTERNAL_ERROR"
    assert session.questions[0].suggested_answer is None


@pytest.mark.asyncio
async def test_generate_for_last_interviewer_registers_question_and_emits(session_service, events):
    ollama = FakeOllama(output=VALID_OUTPUT)
    service = _service(session_service, events, ollama)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    session.segments.append(
        TranscriptSegment(segment_id=1, text="Tell me about Node.js?", language="en", start_time=0.0, end_time=1.0, speaker=SPEAKER_INTERVIEWER)
    )
    session.speaker_mode = SPEAKER_USER

    service.start_generation_for_last_interviewer(session.session_id)
    await asyncio.sleep(0.05)

    assert len(session.questions) == 1
    assert session.questions[0].segment_id == 1
    assert session.questions[0].suggested_answer is not None
    types = [e["event"] for e in events.emitted]
    assert "question_detected" in types
    assert "suggestion_ready" in types


@pytest.mark.asyncio
async def test_generate_for_last_interviewer_without_segment_is_noop(session_service, events):
    ollama = FakeOllama(output=VALID_OUTPUT)
    service = _service(session_service, events, ollama)
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")

    service.start_generation_for_last_interviewer(session.session_id)
    await asyncio.sleep(0.05)

    assert session.questions == []
    assert ollama.calls == []


def _history_session(max_context, pre="ctx"):
    """Session with ``max_context + 1`` conversation bubbles (alternating speakers)."""
    session_service = SessionService()
    session = session_service.create_session(pre, "en", "qwen2.5:7b")
    texts = [(SPEAKER_INTERVIEWER if i % 2 == 1 else SPEAKER_USER, f"Bubble {i}") for i in range(1, max_context + 2)]
    _append_segments(session, texts)
    return session


def _service_for_history(max_context):
    return AssistantService(
        session_service=SessionService(),
        ollama_client=FakeOllama(output=VALID_OUTPUT),
        max_context_questions=max_context,
        events=FakeEvents(),
    )


def test_context_window_evicts_oldest_bubble():
    session = _history_session(max_context=5)
    question = Question(question_id=99, text="Current?", language="en")
    prompt = _service_for_history(5)._build_prompt(session, question, "en")
    # Only the last 5 conversation bubbles appear in the history.
    assert "[interviewer] Bubble 1" not in prompt
    assert "Bubble 2" in prompt
    assert "Bubble 6" in prompt
    assert "Current?" in prompt
    assert "INTERVIEWER QUESTION IN EN" in prompt


def test_prompt_contains_context_history_and_language():
    session = _history_session(max_context=2)
    question = Question(question_id=1, text="Hello?", language="en")
    prompt = _service_for_history(2)._build_prompt(session, question, "pt")
    assert "INTERVIEW CONTEXT:" in prompt
    assert "CONVERSATION SO FAR:" in prompt
    # With max_context=2 and 3 bubbles, the oldest is evicted.
    assert "Bubble 2" in prompt
    assert "Bubble 1" not in prompt
    assert "INTERVIEWER QUESTION IN PT" in prompt


def test_prompt_omits_context_block_when_empty():
    session = _history_session(max_context=2, pre="   ")
    question = Question(question_id=1, text="Hello?", language="en")
    prompt = _service_for_history(2)._build_prompt(session, question, "en")
    assert "INTERVIEW CONTEXT:" not in prompt
    assert "CONVERSATION SO FAR:" in prompt
    assert "INTERVIEWER QUESTION IN EN" in prompt


def test_prompt_omits_answer_level_instruction_when_unset():
    session = _history_session(max_context=2)
    question = Question(question_id=1, text="Hello?", language="en")
    prompt = _service_for_history(2)._build_prompt(session, question, "en")
    assert "CEFR language level" not in prompt


def test_prompt_includes_answer_level_instruction_when_set():
    session_service = SessionService()
    session = session_service.create_session("ctx", "en", "qwen2.5:7b", answer_level="b1")
    question = Question(question_id=1, text="Hello?", language="en")
    prompt = _service_for_history(5)._build_prompt(session, question, "en")
    assert "Write the ANSWER at CEFR language level B1:" in prompt
    assert "vocabulary and grammar appropriate for that level" in prompt


def test_prompt_uses_uppercase_level_label():
    session_service = SessionService()
    session = session_service.create_session("ctx", "en", "qwen2.5:7b", answer_level="c1")
    question = Question(question_id=1, text="Hello?", language="en")
    prompt = _service_for_history(5)._build_prompt(session, question, "en")
    assert "CEFR language level C1:" in prompt


def test_history_groups_consecutive_segments_into_bubbles():
    session_service = SessionService()
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    _append_segments(
        session,
        [
            (SPEAKER_INTERVIEWER, "Tell me"),
            (SPEAKER_INTERVIEWER, "about yourself"),
            (SPEAKER_USER, "I am Ana"),
        ],
    )
    prompt = _service_for_history(5)._build_prompt(
        session,
        Question(question_id=1, text="Next?", language="en"),
        "en",
    )
    assert "[interviewer] Tell me about yourself" in prompt
    assert "[user] I am Ana" in prompt


def test_history_splits_bubbles_on_pause_gap():
    """The context history mirrors the chat overlay: a pause gap longer than
    the threshold starts a new bubble even for the same speaker."""
    session_service = SessionService()
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    session.segments = [
        TranscriptSegment(segment_id=1, text="First.", language="en", start_time=0.0, end_time=5.0, speaker=SPEAKER_INTERVIEWER),
        # 25 s gap (> threshold) -> a separate bubble despite the same speaker.
        TranscriptSegment(segment_id=2, text="Second.", language="en", start_time=30.0, end_time=35.0, speaker=SPEAKER_INTERVIEWER),
    ]
    service = AssistantService(
        session_service=SessionService(),
        ollama_client=FakeOllama(output=VALID_OUTPUT),
        max_context_questions=5,
        events=FakeEvents(),
        pause_threshold_seconds=1.5,
    )
    prompt = service._build_prompt(
        session,
        Question(question_id=1, text="Next?", language="en"),
        "en",
    )
    assert "[interviewer] First." in prompt
    assert "[interviewer] Second." in prompt
    assert "[interviewer] First. Second." not in prompt


def test_history_empty_when_no_segments():
    session_service = SessionService()
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    prompt = _service_for_history(5)._build_prompt(
        session,
        Question(question_id=1, text="Next?", language="en"),
        "en",
    )
    assert "(no previous conversation)" in prompt


# ---------------------------------------------------------------- parser


def test_parse_valid_output():
    translated, answer, translated_answer = parse_model_output(VALID_OUTPUT)
    assert translated == "Cuéntame sobre tu experiencia con Node.js."
    assert answer.startswith("I have five years of experience")
    assert translated_answer.startswith("Tengo cinco años de experiencia")


def test_parse_case_insensitive_markers():
    output = """translation: Hola.
answer: My experience is solid.
answer translation: Mi experiencia es sólida."""
    translated, answer, translated_answer = parse_model_output(output)
    assert translated == "Hola."
    assert answer == "My experience is solid."
    assert translated_answer == "Mi experiencia es sólida."


def test_parse_code_fenced_output():
    output = "```markdown\n" + VALID_OUTPUT + "\n```"
    translated, answer, translated_answer = parse_model_output(output)
    assert translated == "Cuéntame sobre tu experiencia con Node.js."
    assert len(answer) > 0
    assert len(translated_answer) > 0


def test_parse_translation_quotes_stripped():
    output = """TRANSLATION: "Cuéntame sobre tu experiencia."
ANSWER: Solid experience.
ANSWER TRANSLATION: Experiencia sólida."""
    translated, answer, translated_answer = parse_model_output(output)
    assert translated == "Cuéntame sobre tu experiencia."
    assert answer == "Solid experience."
    assert translated_answer == "Experiencia sólida."


def test_parse_multiline_answer():
    output = """TRANSLATION: Hola.
ANSWER: My experience includes:
- Node.js backends
- REST APIs
ANSWER TRANSLATION: Mi experiencia incluye Node.js y APIs REST."""
    translated, answer, translated_answer = parse_model_output(output)
    assert translated == "Hola."
    assert answer == "My experience includes:\n- Node.js backends\n- REST APIs"
    assert translated_answer == "Mi experiencia incluye Node.js y APIs REST."


def test_parse_missing_translation_marker():
    with pytest.raises(AnswerParseError):
        parse_model_output("ANSWER: a\nANSWER TRANSLATION: b")


def test_parse_missing_answer_marker():
    with pytest.raises(AnswerParseError):
        parse_model_output("TRANSLATION: Hola\nANSWER TRANSLATION: b")


def test_parse_missing_answer_translation_marker():
    with pytest.raises(AnswerParseError):
        parse_model_output("TRANSLATION: Hola\nANSWER: a")


def test_parse_empty_answer():
    with pytest.raises(AnswerParseError):
        parse_model_output("TRANSLATION: Hola\nANSWER:   \nANSWER TRANSLATION: b")


def test_parse_empty_answer_translation():
    with pytest.raises(AnswerParseError):
        parse_model_output("TRANSLATION: Hola\nANSWER: a\nANSWER TRANSLATION:   ")


def test_parse_answer_too_long():
    output = (
        f"TRANSLATION: Hola\nANSWER: {'x' * 501}\nANSWER TRANSLATION: b"
    )
    with pytest.raises(AnswerParseError):
        parse_model_output(output)
