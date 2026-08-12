"""Unit tests for the Markdown writer (docs/backend/BUSINESS_RULES.md).

``markdown_writer`` requires 100% coverage (docs/backend/TESTING.md).
The export renders the session as a chat log: speaker-turn bubbles in time
order, each with the original text and its Spanish translation, with
suggested answers attached to the bubble of their question.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from speakassist.domain.errors import ExportError
from speakassist.domain.models import (
    SPEAKER_INTERVIEWER,
    SPEAKER_USER,
    Question,
    Session,
    SuggestedAnswer,
    TranscriptSegment,
)
from speakassist.infrastructure.markdown_writer import (
    build_markdown,
    export_filename,
    write_export,
)

PAUSE_THRESHOLD_SECONDS = 1.5


def _session(**kwargs) -> Session:
    defaults = {
        "model": "qwen2.5:7b",
        "pre_session_context": "Backend interview context.",
        "language": "en",
    }
    defaults.update(kwargs)
    session = Session(**defaults)
    session.start_time = datetime(2026, 8, 10, 18, 30, 0, tzinfo=UTC)
    if "end_time" not in kwargs:
        session.end_time = datetime(2026, 8, 10, 18, 32, 0, tzinfo=UTC)
    session.segments = [
        TranscriptSegment(
            segment_id=1,
            text="Tell me about Node.js.",
            language="en",
            start_time=0.0,
            end_time=3.2,
            speaker=SPEAKER_INTERVIEWER,
            translated_text="Cuéntame sobre Node.js.",
        ),
        TranscriptSegment(
            segment_id=2,
            text="I have experience with NestJS.",
            language="en",
            start_time=4.0,
            end_time=7.5,
            speaker=SPEAKER_USER,
            translated_text="Tengo experiencia con NestJS.",
        ),
    ]
    session.questions = [
        Question(
            question_id=1,
            text="Tell me about Node.js.",
            language="en",
            segment_id=1,
            suggested_answer=SuggestedAnswer(
                question_id=1,
                translated_text="Cuéntame sobre Node.js.",
                answer="I have experience with Node.js and NestJS.",
                translated_answer="Tengo experiencia con Node.js y NestJS.",
            ),
        )
    ]
    return session


def test_export_filename_uses_utc_timestamp():
    session = _session()
    assert export_filename(session) == "interview-20260810-183200.md"


def test_export_filename_uses_start_when_no_end():
    session = _session(end_time=None)
    assert export_filename(session) == "interview-20260810-183000.md"


def test_build_markdown_chat_log_content_order():
    markdown = build_markdown(_session())
    sections = [
        markdown.index("# Exportación de sesión SpeakAssist"),
        markdown.index("## Contexto previo"),
        markdown.index("## Registro del chat"),
    ]
    assert sections == sorted(sections)
    assert "qwen2.5:7b" in markdown
    assert "Backend interview context." in markdown
    # Bubbles with Spanish speaker labels, mm:ss timestamps, original + translation.
    assert "### Entrevistador — 0:00–0:03" in markdown
    assert "**Original (en):** Tell me about Node.js." in markdown
    assert "**Traducción (ES):** Cuéntame sobre Node.js." in markdown
    assert "### Candidato — 0:04–0:07" in markdown
    assert "**Original (en):** I have experience with NestJS." in markdown
    assert "**Traducción (ES):** Tengo experiencia con NestJS." in markdown
    # The suggested answer is attached to its question bubble.
    assert "**Respuesta sugerida:**" in markdown
    assert "I have experience with Node.js and NestJS." in markdown
    assert "**Traducción de la respuesta (ES):**" in markdown
    assert "Tengo experiencia con Node.js y NestJS." in markdown


def test_build_markdown_groups_consecutive_same_speaker_segments():
    session = _session()
    session.questions = []
    session.segments = [
        TranscriptSegment(
            segment_id=1, text="Tell me about Node.js.", language="en",
            start_time=0.0, end_time=2.0, speaker=SPEAKER_INTERVIEWER,
            translated_text="Cuéntame sobre Node.js. ¿Cómo funciona NestJS?",
        ),
        TranscriptSegment(
            segment_id=2, text="How does NestJS work?", language="en",
            start_time=2.0, end_time=6.5, speaker=SPEAKER_INTERVIEWER,
        ),
        # A later same-speaker segment WITHOUT a translation clears the bubble
        # translation: the bubble translation is always its LAST segment's
        # (segment_translated contract), never a stale partial one.
        TranscriptSegment(
            segment_id=3, text="Could you expand on that?", language="en",
            start_time=6.5, end_time=9.0, speaker=SPEAKER_INTERVIEWER,
        ),
        TranscriptSegment(
            segment_id=4, text="I use modules.", language="en",
            start_time=10.0, end_time=12.0, speaker=SPEAKER_USER,
        ),
    ]
    markdown = build_markdown(session)
    # All interviewer segments form ONE bubble with the concatenated text;
    # its last segment has no translation, so the bubble renders original only.
    assert "### Entrevistador — 0:00–0:09" in markdown
    assert "**Original (en):** Tell me about Node.js. How does NestJS work? Could you expand on that?" in markdown
    assert "**Traducción (ES):**" not in markdown
    # The user segment is a second bubble WITHOUT translation.
    assert "### Candidato — 0:10–0:12" in markdown
    assert "I use modules." in markdown
    assert markdown.count("**Traducción (ES):**") == 0


def test_build_markdown_splits_same_speaker_bubbles_on_pause_gaps():
    """Bubbles separated by a pause longer than the threshold render as
    separate paragraphs with their own timestamps, like the chat overlay."""
    session = _session()
    session.questions = []
    session.segments = [
        TranscriptSegment(
            segment_id=1, text="First question?", language="en",
            start_time=0.0, end_time=5.0, speaker=SPEAKER_INTERVIEWER,
            translated_text="¿Primera pregunta?",
        ),
        # 25 s gap -> a new bubble despite the same speaker.
        TranscriptSegment(
            segment_id=2, text="Second question?", language="en",
            start_time=30.0, end_time=35.0, speaker=SPEAKER_INTERVIEWER,
            translated_text="¿Segunda pregunta?",
        ),
        # 40 s gap -> a third bubble.
        TranscriptSegment(
            segment_id=3, text="Third question?", language="en",
            start_time=75.0, end_time=80.0, speaker=SPEAKER_INTERVIEWER,
            translated_text="¿Tercera pregunta?",
        ),
    ]
    markdown = build_markdown(session, pause_threshold_seconds=PAUSE_THRESHOLD_SECONDS)
    # Each bubble is a separate heading/paragraph with its own mm:ss range.
    assert "### Entrevistador — 0:00–0:05" in markdown
    assert "**Original (en):** First question?" in markdown
    assert "**Traducción (ES):** ¿Primera pregunta?" in markdown
    assert "### Entrevistador — 0:30–0:35" in markdown
    assert "**Original (en):** Second question?" in markdown
    assert "**Traducción (ES):** ¿Segunda pregunta?" in markdown
    assert "### Entrevistador — 1:15–1:20" in markdown
    assert "**Original (en):** Third question?" in markdown
    assert "**Traducción (ES):** ¿Tercera pregunta?" in markdown
    # No bubble mixes the texts of another.
    assert markdown.count("### Entrevistador") == 3


def test_build_markdown_question_without_answer():
    session = _session()
    session.questions[0].suggested_answer = None
    markdown = build_markdown(session)
    assert "**Respuesta sugerida:**" not in markdown
    assert "_No se generó respuesta sugerida._" in markdown


def test_build_markdown_orphan_question_rendered_in_annex():
    session = _session()
    # A question whose source segment is unknown cannot be attached to a
    # bubble; it is rendered in the final annex section instead.
    session.questions.append(
        Question(
            question_id=2,
            text="Why do you want this job?",
            language="en",
            segment_id=None,
            suggested_answer=SuggestedAnswer(
                question_id=2,
                translated_text="¿Por qué quieres este trabajo?",
                answer="Because of the stack and the team.",
                translated_answer="Por el stack y el equipo.",
            ),
        )
    )
    markdown = build_markdown(session)
    assert "## Preguntas y respuestas sugeridas" in markdown
    assert "### Pregunta 2" in markdown
    assert "**Original (en):** Why do you want this job?" in markdown
    assert "Because of the stack and the team." in markdown
    assert "Por el stack y el equipo." in markdown


def test_build_markdown_without_context():
    session = _session(pre_session_context="")
    markdown = build_markdown(session)
    assert "_No se proporcionó contexto previo._" in markdown


def test_build_markdown_empty_session():
    markdown = build_markdown(Session())
    assert "_No hay segmentos transcritos._" in markdown
    assert "## Registro del chat" in markdown
    assert "## Preguntas y respuestas sugeridas" not in markdown


def test_write_export_writes_file(tmp_path):
    session = _session()
    path = write_export(session, str(tmp_path))
    assert path.endswith("interview-20260810-183200.md")
    content = (tmp_path / "interview-20260810-183200.md").read_text(encoding="utf-8")
    assert "# Exportación de sesión SpeakAssist" in content
    assert "**Traducción (ES):** Cuéntame sobre Node.js." in content


def test_write_export_overwrites_colliding_name(tmp_path):
    session = _session()
    write_export(session, str(tmp_path))
    write_export(session, str(tmp_path))
    assert (tmp_path / "interview-20260810-183200.md").exists()


def test_write_export_failure_raises_export_error(tmp_path):
    blocker = tmp_path / "blocker"
    blocker.write_text("not a directory", encoding="utf-8")
    session = _session()
    with pytest.raises(ExportError):
        write_export(session, str(blocker))
