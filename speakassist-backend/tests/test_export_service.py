"""Unit tests for the export service (docs/backend/BUSINESS_RULES.md)."""

from __future__ import annotations

import pytest

from speakassist.application.export_service import ExportService
from speakassist.application.session_service import SessionService
from speakassist.domain.errors import SessionNotEndedError, SessionNotFoundError
from speakassist.domain.models import SPEAKER_INTERVIEWER, TranscriptSegment


@pytest.fixture()
def session_service() -> SessionService:
    return SessionService()


def _service(session_service: SessionService, tmp_path) -> ExportService:
    return ExportService(session_service=session_service, export_dir=str(tmp_path))


def test_export_active_session_rejected(session_service, tmp_path):
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    with pytest.raises(SessionNotEndedError):
        _service(session_service, tmp_path).export(session.session_id)


def test_export_unknown_session_rejected(session_service, tmp_path):
    with pytest.raises(SessionNotFoundError):
        _service(session_service, tmp_path).export("00000000-0000-0000-0000-000000000000")


def test_export_ended_session_writes_file(session_service, tmp_path):
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    session_service.stop_session(session.session_id)
    result = _service(session_service, tmp_path).export(session.session_id)

    assert result["file_name"].startswith("interview-")
    assert result["file_name"].endswith(".md")
    assert result["export_path"].endswith(result["file_name"])
    assert (tmp_path / result["file_name"]).exists()


def test_export_can_run_multiple_times(session_service, tmp_path):
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    session_service.stop_session(session.session_id)
    service = _service(session_service, tmp_path)
    first = service.export(session.session_id)
    second = service.export(session.session_id)
    assert first["file_name"] == second["file_name"]


def test_export_splits_same_speaker_bubbles_on_pause(session_service, tmp_path):
    session = session_service.create_session("ctx", "en", "qwen2.5:7b")
    # Two interviewer bubbles separated by a 25 s pause (over the 1.5 s
    # threshold): the export must render them as separate paragraphs.
    session.segments = [
        TranscriptSegment(
            segment_id=1, text="First question?", language="en",
            start_time=0.0, end_time=5.0, speaker=SPEAKER_INTERVIEWER,
        ),
        TranscriptSegment(
            segment_id=2, text="Second question?", language="en",
            start_time=30.0, end_time=35.0, speaker=SPEAKER_INTERVIEWER,
        ),
    ]
    session_service.stop_session(session.session_id)
    service = ExportService(
        session_service=session_service,
        export_dir=str(tmp_path),
        pause_threshold_seconds=1.5,
    )
    result = service.export(session.session_id)
    content = (tmp_path / result["file_name"]).read_text(encoding="utf-8")
    assert "### Entrevistador — 0:00–0:05" in content
    assert "### Entrevistador — 0:30–0:35" in content
