"""Export application service.

Module contract in docs/backend/MODULES.md:

- Generate a Markdown file for an ended session.
- Write the file to ``EXPORT_DIR``.
- Return the generated file path.

Export rules in docs/backend/BUSINESS_RULES.md:

- Export requires an ``ended`` session (``SESSION_NOT_ENDED`` otherwise).
- Export is manual and can run more than once.
- The file name is ``interview-YYYYMMDD-HHMMSS.md`` in UTC.
- On write failure, return ``EXPORT_ERROR``.
"""

from __future__ import annotations

from speakassist.domain.errors import SessionNotEndedError
from speakassist.domain.models import SESSION_STATUS_ENDED
from speakassist.infrastructure.markdown_writer import write_export


class ExportService:
    def __init__(
        self,
        session_service,
        export_dir: str,
        pause_threshold_seconds: float | None = None,
    ) -> None:
        self._session_service = session_service
        self._export_dir = export_dir
        # Mirrors the live pause split (PAUSE_QUESTION_THRESHOLD_MS) so the
        # export renders the same speaker bubbles the chat overlay showed.
        self._pause_threshold_seconds = pause_threshold_seconds

    def export(self, session_id: str) -> dict:
        """Export an ended session to Markdown. Returns ExportResponse fields."""
        session = self._session_service.get_session(session_id)
        if session.status != SESSION_STATUS_ENDED:
            raise SessionNotEndedError()
        path = write_export(session, self._export_dir, self._pause_threshold_seconds)
        return {
            "export_path": path,
            "file_name": path.rsplit("/", 1)[-1],
        }
