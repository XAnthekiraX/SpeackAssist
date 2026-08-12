"""Markdown export writer.

Export rules in docs/backend/BUSINESS_RULES.md:

- File name ``interview-YYYYMMDD-HHMMSS.md`` in UTC.
- File written to ``EXPORT_DIR``.
- Content order (Spanish labels): headings (session id, date, language,
  model), pre-session context, the chat log — transcript segments grouped
  into speaker-turn bubbles in time order (a pause gap longer than
  ``PAUSE_QUESTION_THRESHOLD_MS`` starts a new bubble even for the same
  speaker, matching the chat overlay), each with the original text and its
  Spanish translation (``TranscriptSegment.translated_text``) when
  available, with ``mm:ss`` timestamps — and suggested answers attached to
  the bubble of their question (answer + Spanish translation). Questions
  that cannot be mapped to a bubble are rendered in a final annex.
- On write failure, raise ``EXPORT_ERROR``.
"""

from __future__ import annotations

import logging
import os
from datetime import UTC
from pathlib import Path

from speakassist.domain.errors import ExportError
from speakassist.domain.models import (
    SPEAKER_INTERVIEWER,
    ConversationBubble,
    Session,
    group_conversation_bubbles,
)
from speakassist.logging.json_formatter import EVENT_EXPORT_GENERATED

logger = logging.getLogger("speakassist.infrastructure.markdown")

EXPORT_FILE_PREFIX = "interview"
EXPORT_FILE_EXTENSION = ".md"

# Spanish labels for the exported chat log.
SPEAKER_LABELS = {
    SPEAKER_INTERVIEWER: "Entrevistador",
    "user": "Candidato",
}


def _format_timestamp(iso_z: str) -> str:
    return iso_z.replace("T", " ").replace("Z", "")


def _format_seconds(seconds: float) -> str:
    """Render seconds as ``mm:ss`` (the same format the overlay uses)."""
    total = max(0, int(seconds))
    minutes, secs = divmod(total, 60)
    return f"{minutes}:{secs:02d}"


def _bubble_heading(speaker: str, start: float, end: float) -> str:
    label = SPEAKER_LABELS.get(speaker, speaker)
    return f"### {label} — {_format_seconds(start)}–{_format_seconds(end)}"


def _in_bubble(question, bubble: ConversationBubble) -> bool:
    """Whether a question's source segment belongs to the bubble."""
    if question.segment_id is None:
        return False
    return bubble.first_segment_id <= question.segment_id <= bubble.last_segment_id


def _maps_to_any_bubble(question, bubbles: list[ConversationBubble]) -> bool:
    return any(_in_bubble(question, bubble) for bubble in bubbles)


def _append_suggestion(lines: list[str], question) -> None:
    """Append the suggested-answer block for a question (answer + translation)."""
    lines.append("")
    if question.suggested_answer is None:
        lines.append("_No se generó respuesta sugerida._")
        lines.append("")
        return
    answer = question.suggested_answer
    lines.append("**Respuesta sugerida:**")
    lines.append(answer.answer)
    lines.append("")
    lines.append("**Traducción de la respuesta (ES):**")
    lines.append(answer.translated_answer)
    lines.append("")


def build_markdown(session: Session, pause_threshold_seconds: float | None = None) -> str:
    """Render the export content following the documented order.

    ``pause_threshold_seconds`` mirrors the live pause split
    (``PAUSE_QUESTION_THRESHOLD_MS``): gaps longer than the threshold between
    two consecutive segments of the same speaker start a new bubble, matching
    the chat overlay. ``None`` groups only by speaker turn.
    """
    lines: list[str] = []
    lines.append("# Exportación de sesión SpeakAssist")
    lines.append("")
    lines.append(f"- **ID de sesión:** `{session.session_id}`")
    lines.append(f"- **Fecha:** {_format_timestamp(session.start_time.isoformat().replace('+00:00', 'Z'))}")
    lines.append(f"- **Idioma:** {session.effective_language or 'auto'}")
    lines.append(f"- **Modelo:** {session.model}")
    lines.append("")

    lines.append("## Contexto previo")
    lines.append("")
    lines.append(session.pre_session_context or "_No se proporcionó contexto previo._")
    lines.append("")

    lines.append("## Registro del chat")
    lines.append("")
    bubbles = group_conversation_bubbles(session.segments, pause_threshold_seconds)
    if not bubbles:
        lines.append("_No hay segmentos transcritos._")
        lines.append("")
    else:
        for bubble in bubbles:
            lines.append(_bubble_heading(bubble.speaker, bubble.start_time, bubble.end_time))
            lines.append(f"**Original ({bubble.language}):** {bubble.text}")
            if bubble.translated_text is not None:
                lines.append("")
                lines.append(f"**Traducción (ES):** {bubble.translated_text}")
            questions = [q for q in session.questions if _in_bubble(q, bubble)]
            if questions:
                for question in questions:
                    _append_suggestion(lines, question)
            else:
                lines.append("")

    # Defensive annex: questions whose source segment is unknown or was not
    # transcribed must never be lost from the export.
    orphans = [q for q in session.questions if not _maps_to_any_bubble(q, bubbles)]
    if orphans:
        lines.append("## Preguntas y respuestas sugeridas")
        lines.append("")
        for question in orphans:
            lines.append(f"### Pregunta {question.question_id}")
            lines.append(f"**Original ({question.language}):** {question.text}")
            _append_suggestion(lines, question)

    return "\n".join(lines)


def export_filename(session: Session) -> str:
    """Build the file name ``interview-YYYYMMDD-HHMMSS.md`` in UTC."""
    timestamp = session.end_time or session.start_time
    # Session timestamps are timezone-aware UTC; render the name in UTC.
    stamp = timestamp.astimezone(UTC).strftime("%Y%m%d-%H%M%S")
    return f"{EXPORT_FILE_PREFIX}-{stamp}{EXPORT_FILE_EXTENSION}"


def write_export(
    session: Session, export_dir: str, pause_threshold_seconds: float | None = None
) -> str:
    """Write the session export and return the absolute file path."""
    file_name = export_filename(session)
    directory = Path(export_dir)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / file_name
        path.write_text(build_markdown(session, pause_threshold_seconds), encoding="utf-8")
    except OSError as exc:
        logger.exception(
            "Export write failed",
            extra={"event": EVENT_EXPORT_GENERATED, "session_id": session.session_id},
        )
        raise ExportError() from exc
    logger.info(
        "Export generated",
        extra={
            "event": EVENT_EXPORT_GENERATED,
            "session_id": session.session_id,
            "extra": {"file_name": file_name},
        },
    )
    return os.path.abspath(str(path))
