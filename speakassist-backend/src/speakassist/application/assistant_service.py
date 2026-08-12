"""Assistant application service.

Module contract in docs/backend/MODULES.md:

- Build the model prompt from pre-session context, the last conversation
  bubbles, and the current question.
- Request a Suggested Answer from Ollama.
- Translate the question to Spanish.
- Generate ONE context-aware suggested answer in the interview language and
  its Spanish translation.
- Parse and validate the model output.
- Store the Suggested Answer in the session.

Generation rules in docs/backend/BUSINESS_RULES.md:

- Generation for a question runs exactly once; a repeated attempt emits
  ``QUESTION_ALREADY_ANSWERED`` on the events channel.
- The context window contains the pre-session context (when provided), the
  last ``MAX_CONTEXT_QUESTIONS`` conversation bubbles (both speakers), and the
  current question; the oldest bubble is evicted at the limit.
- One prompt requests the Spanish translation, exactly one suggested answer,
  and its Spanish translation.
- The output MUST contain ``TRANSLATION:``, ``ANSWER:``, and
  ``ANSWER TRANSLATION:`` markers; missing markers, an empty answer, or an
  answer exceeding ``MAX_ANSWER_LENGTH`` characters produce
  ``ANSWER_PARSE_ERROR``.
- On any generation failure, emit ``suggestion_failed`` and continue.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any, Protocol

from speakassist.domain.errors import (
    AnswerParseError,
    ModelNotFoundError,
    OllamaTimeoutError,
    OllamaUnavailableError,
)
from speakassist.domain.events import (
    EVENT_ERROR,
    EVENT_QUESTION_DETECTED,
    EVENT_SUGGESTION_FAILED,
    EVENT_SUGGESTION_READY,
    ErrorEvent,
    QuestionDetectedEvent,
    SuggestionFailedEvent,
    SuggestionReadyEvent,
    with_event_type,
)
from speakassist.domain.models import (
    Question,
    Session,
    SuggestedAnswer,
    group_conversation_bubbles,
)
from speakassist.logging.json_formatter import (
    EVENT_QUESTION_DETECTED as LOG_QUESTION_DETECTED,
)
from speakassist.logging.json_formatter import (
    EVENT_SUGGESTION_FAILED as LOG_SUGGESTION_FAILED,
)
from speakassist.logging.json_formatter import (
    EVENT_SUGGESTION_READY as LOG_SUGGESTION_READY,
)
from speakassist.logging.json_formatter import (
    EVENT_SUGGESTION_REQUESTED,
)

logger = logging.getLogger("speakassist.application.assistant")

PROMPT_TEMPLATE = """You are an interview assistant. Answer only inside the requested structure.

{pre_session_context}CONVERSATION SO FAR:
{history}

Suggest exactly ONE answer to the interviewer question below. If the question
is technical or not about the candidate's profile, answer it technically using
the conversation context. If the question is about the candidate, base the
answer on the interview context provided.

{answer_level_instruction}INTERVIEWER QUESTION IN {language}: {question_text}

Return exactly:
TRANSLATION: the question translated to Spanish.
ANSWER: the suggested answer in {language}.
ANSWER TRANSLATION: the suggested answer translated to Spanish."""

MAX_ANSWER_LENGTH = 500


class OllamaClientProtocol(Protocol):
    async def generate(self, model: str, prompt: str) -> str: ...


class AssistantService:
    def __init__(
        self,
        session_service,
        ollama_client: OllamaClientProtocol,
        max_context_questions: int,
        events: Any,
        pause_threshold_seconds: float | None = None,
    ) -> None:
        self._session_service = session_service
        self._ollama = ollama_client
        self._max_context_questions = max_context_questions
        self._events = events
        # Mirrors the pause split the chat overlay and the export apply
        # (PAUSE_QUESTION_THRESHOLD_MS) so the context bubbles match what the
        # user actually saw; None groups only by speaker turn.
        self._pause_threshold_seconds = pause_threshold_seconds
        self._tasks: set[asyncio.Task] = set()

    def start_generation_for_last_interviewer(self, session_id: str) -> None:
        """Fire-and-forget generation for the last interviewer segment.

        Called by ``POST /sessions/{id}/speaker`` when the toggle switches to
        ``user``. The last interviewer segment becomes the current question;
        a repeated toggle for the same segment applies the
        ``QUESTION_ALREADY_ANSWERED`` rule.
        """
        task = asyncio.create_task(self._generate_for_last_interviewer(session_id))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _generate_for_last_interviewer(self, session_id: str) -> None:
        session = self._session_service.get_session(session_id)
        segment = self._session_service.last_interviewer_segment(session_id)
        # No-op inside the fire-and-forget task: the route validates the
        # segment before spawning this task, so a missing segment is a
        # defensive return, never a user-facing error.
        if segment is None:
            return
        question = self._find_question_for_segment(session, segment.segment_id)
        if question is None:
            question = Question(
                question_id=session.next_question_id(),
                text=segment.text,
                language=segment.language,
                segment_id=segment.segment_id,
            )
            session.questions.append(question)
            logger.info(
                "Question detected",
                extra={
                    "event": LOG_QUESTION_DETECTED,
                    "session_id": session.session_id,
                    "extra": {"question_id": question.question_id, "segment_id": segment.segment_id},
                },
            )
            payload = with_event_type(
                EVENT_QUESTION_DETECTED,
                QuestionDetectedEvent(
                    session_id=session.session_id,
                    question_id=str(question.question_id),
                    text=question.text,
                    language=question.language,
                ).to_payload(),
            )
            self._events.emit(session.session_id, payload)
        await self.generate_for_question(session.session_id, question.question_id)

    @staticmethod
    def _find_question_for_segment(session: Session, segment_id: int | None) -> Question | None:
        if segment_id is None:
            return None
        for question in session.questions:
            if question.segment_id == segment_id:
                return question
        return None

    async def generate_for_question(self, session_id: str, question_id: int) -> None:
        session = self._session_service.get_session(session_id)
        question = self._find_question(session, question_id)
        if question is None:
            return
        if question.suggested_answer is not None:
            # A repeated generation attempt returns QUESTION_ALREADY_ANSWERED.
            payload = with_event_type(
                EVENT_ERROR,
                ErrorEvent(
                    session_id=session_id,
                    code="QUESTION_ALREADY_ANSWERED",
                    message="The question already has a suggested answer.",
                ).to_payload(),
            )
            self._events.emit(session_id, payload)
            return

        language = session.effective_language or "en"
        prompt = self._build_prompt(session, question, language)
        logger.debug(
            "Suggestion requested",
            extra={
                "event": EVENT_SUGGESTION_REQUESTED,
                "session_id": session_id,
                "extra": {"question_id": question_id, "model": session.model},
            },
        )
        try:
            raw_output = await self._ollama.generate(session.model, prompt)
            try:
                translated_text, answer, translated_answer = parse_model_output(raw_output)
            except AnswerParseError:
                # A malformed first attempt is common with quantized models;
                # retry once before surfacing suggestion_failed.
                logger.warning(
                    "Answer parse failed; retrying once",
                    extra={
                        "event": LOG_SUGGESTION_FAILED,
                        "session_id": session_id,
                        "extra": {"question_id": question_id, "code": "ANSWER_PARSE_ERROR"},
                    },
                )
                raw_output = await self._ollama.generate(session.model, prompt)
                translated_text, answer, translated_answer = parse_model_output(raw_output)
            question.suggested_answer = SuggestedAnswer(
                question_id=question_id,
                translated_text=translated_text,
                answer=answer,
                translated_answer=translated_answer,
            )
            self._emit_suggestion_ready(session_id, question)
        except (AnswerParseError, ModelNotFoundError, OllamaTimeoutError, OllamaUnavailableError) as exc:
            self._emit_suggestion_failed(session_id, question_id, exc.code, exc.message)
        except Exception:  # any generation failure emits suggestion_failed
            # BUSINESS_RULES.md: "On any generation failure, emit suggestion_failed
            # and continue the session." Unexpected failures (e.g. malformed
            # Ollama JSON) must not kill the background task silently.
            logger.warning(
                "Suggestion failed unexpectedly",
                exc_info=True,
                extra={
                    "event": LOG_SUGGESTION_FAILED,
                    "session_id": session_id,
                    "extra": {"question_id": question_id, "code": "INTERNAL_ERROR"},
                },
            )
            self._emit_suggestion_failed(
                session_id,
                question_id,
                "INTERNAL_ERROR",
                "The answer generation failed unexpectedly.",
            )

    def _emit_suggestion_ready(self, session_id: str, question: Question) -> None:
        answer = question.suggested_answer
        if answer is None:
            return
        logger.info(
            "Suggestion ready",
            extra={
                "event": LOG_SUGGESTION_READY,
                "session_id": session_id,
                "extra": {
                    "question_id": question.question_id,
                    "answer_length": len(answer.answer),
                },
            },
        )
        payload = with_event_type(
            EVENT_SUGGESTION_READY,
            SuggestionReadyEvent(
                session_id=session_id,
                question_id=str(question.question_id),
                translated_text=answer.translated_text,
                answer=answer.answer,
                translated_answer=answer.translated_answer,
            ).to_payload(),
        )
        self._events.emit(session_id, payload)

    def _emit_suggestion_failed(self, session_id: str, question_id: int, error_code: str, message: str) -> None:
        logger.warning(
            "Suggestion failed",
            extra={
                "event": LOG_SUGGESTION_FAILED,
                "session_id": session_id,
                "extra": {"question_id": question_id, "code": error_code},
            },
        )
        payload = with_event_type(
            EVENT_SUGGESTION_FAILED,
            SuggestionFailedEvent(
                session_id=session_id,
                question_id=str(question_id),
                error_code=error_code,
                message=message,
            ).to_payload(),
        )
        self._events.emit(session_id, payload)

    @staticmethod
    def _find_question(session: Session, question_id: int) -> Question | None:
        for question in session.questions:
            if question.question_id == question_id:
                return question
        return None

    def _build_prompt(self, session: Session, question: Question, language: str) -> str:
        history = self._build_history(session)
        # The INTERVIEW CONTEXT block is omitted when no context was provided.
        context = session.pre_session_context.strip()
        context_block = f"INTERVIEW CONTEXT:\n{context}\n\n" if context else ""
        # The CEFR answer level instruction is omitted when no level was set.
        level_instruction = ""
        if session.answer_level:
            level_instruction = (
                f"Write the ANSWER at CEFR language level {session.answer_level.upper()}: "
                "use only vocabulary and grammar appropriate for that level.\n\n"
            )
        return PROMPT_TEMPLATE.format(
            pre_session_context=context_block,
            history=history,
            answer_level_instruction=level_instruction,
            language=language.upper(),
            question_text=question.text,
        )

    def _build_history(self, session: Session) -> str:
        """Last ``MAX_CONTEXT_QUESTIONS`` conversation bubbles (speaker + text).

        Segments are grouped into consecutive same-speaker bubbles (the shared
        ``group_conversation_bubbles`` domain helper, mirroring the chat UI and
        the Markdown export), so the suggestion is grounded in what was
        actually said (including the candidate's previous answers).
        """
        bubbles = group_conversation_bubbles(session.segments, self._pause_threshold_seconds)
        window = bubbles[-self._max_context_questions :]
        if not window:
            return "(no previous conversation)"
        return "\n".join(f"[{bubble.speaker}] {bubble.text}" for bubble in window)


def _strip_code_fence(raw_output: str) -> str:
    """Remove an optional markdown code fence wrapping the model output."""
    text = raw_output.strip()
    if text.startswith("```"):
        first_newline = text.find("\n")
        if first_newline == -1:
            return ""
        text = text[first_newline + 1 :].strip()
    if text.endswith("```"):
        text = text[: -len("```")].rstrip()
    return text


def parse_model_output(raw_output: str) -> tuple[str, str, str]:
    """Parse the model output into (question translation, answer, answer translation).

    Locates ``TRANSLATION:``, ``ANSWER:``, and ``ANSWER TRANSLATION:`` markers
    case-insensitively. An optional markdown code fence around the output is
    stripped first; surrounding quotes are removed from the values. A missing
    marker, an empty answer, or an answer longer than ``MAX_ANSWER_LENGTH``
    raises ``AnswerParseError``.
    """
    raw_output = _strip_code_fence(raw_output)
    # Line-anchored so ``ANSWER TRANSLATION:`` is not mistaken for the
    # question translation marker.
    translation_match = re.search(
        r"(?m)^\s*TRANSLATION:\s*(.+)$", raw_output, flags=re.IGNORECASE
    )
    if translation_match is None:
        raise AnswerParseError("Missing TRANSLATION marker in model output.")
    translated_text = translation_match.group(1).strip()
    if len(translated_text) >= 2 and translated_text[0] == '"' and translated_text[-1] == '"':
        translated_text = translated_text[1:-1].strip()

    answer_match = re.search(
        r"ANSWER:\s*(.*?)(?=ANSWER TRANSLATION:|\Z)",
        raw_output,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if answer_match is None:
        raise AnswerParseError("Missing ANSWER marker in model output.")
    answer = answer_match.group(1).strip()

    translated_answer_match = re.search(
        r"ANSWER TRANSLATION:\s*(.*)",
        raw_output,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if translated_answer_match is None:
        raise AnswerParseError("Missing ANSWER TRANSLATION marker in model output.")
    translated_answer = translated_answer_match.group(1).strip()

    if not answer:
        raise AnswerParseError("Empty ANSWER in model output.")
    if not translated_answer:
        raise AnswerParseError("Empty ANSWER TRANSLATION in model output.")
    if len(answer) > MAX_ANSWER_LENGTH:
        raise AnswerParseError(f"Answer exceeds {MAX_ANSWER_LENGTH} characters.")
    return translated_text, answer, translated_answer
