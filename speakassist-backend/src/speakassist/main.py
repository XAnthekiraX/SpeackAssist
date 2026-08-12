"""FastAPI application entry point.

Wires the application services, infrastructure clients, and routers together.
All configuration comes from environment variables (docs/backend/DEPLOYMENT.md).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from speakassist.api.errors import register_exception_handlers
from speakassist.api.routes import config, models, sessions, websocket
from speakassist.api.routes.websocket import AudioConnectionManager, EventBroadcaster
from speakassist.application.assistant_service import AssistantService
from speakassist.application.export_service import ExportService
from speakassist.application.session_service import SessionService
from speakassist.application.transcription_service import TranscriptionService
from speakassist.application.translation_service import TranslationService
from speakassist.config import Settings
from speakassist.infrastructure.google_translate_client import GoogleTranslateClient
from speakassist.infrastructure.ollama_client import OllamaClient
from speakassist.infrastructure.whisper_engine import FasterWhisperEngine, WhisperEngine
from speakassist.logging.json_formatter import setup_logging

logger = logging.getLogger("speakassist.main")

API_PREFIX = "/api/v1"

# CORS per docs/backend/SECURITY.md: http://localhost:*, http://127.0.0.1:*,
# and tauri://localhost. Methods GET/POST, header Content-Type, no credentials.
ALLOWED_ORIGIN_REGEX = r"^(http://localhost|http://127\.0\.0\.1)(:\d+)?$|^tauri://localhost$"


@dataclass
class AppContext:
    """Shared dependencies exposed to the routes through ``app.state``."""

    settings: Settings
    session_service: SessionService
    transcription_service: TranscriptionService
    assistant_service: AssistantService
    translation_service: TranslationService
    export_service: ExportService
    ollama_client: OllamaClient
    audio_connections: AudioConnectionManager
    event_broadcaster: EventBroadcaster


def create_app(
    settings: Settings | None = None,
    whisper_engine: WhisperEngine | None = None,
    ollama_client: OllamaClient | None = None,
    translation_client: GoogleTranslateClient | None = None,
) -> FastAPI:
    """Build the application with dependency injection for testability."""
    settings = settings or Settings()
    setup_logging(settings.log_level)

    event_broadcaster = EventBroadcaster()
    audio_connections = AudioConnectionManager()
    session_service = SessionService(events=event_broadcaster)
    ollama = ollama_client or OllamaClient(settings.ollama_base_url)
    assistant_service = AssistantService(
        session_service=session_service,
        ollama_client=ollama,
        max_context_questions=settings.max_context_questions,
        events=event_broadcaster,
        pause_threshold_seconds=settings.pause_question_threshold_ms / 1000,
    )
    translator = translation_client or GoogleTranslateClient()
    translation_service = TranslationService(
        session_service=session_service,
        translation_client=translator,
        events=event_broadcaster,
    )
    whisper = whisper_engine or FasterWhisperEngine(settings.whisper_model_size)
    transcription_service = TranscriptionService(
        session_service=session_service,
        whisper_engine=whisper,
        translation_service=translation_service,
        events=event_broadcaster,
        pause_threshold_seconds=settings.pause_question_threshold_ms / 1000,
    )
    export_service = ExportService(
        session_service=session_service,
        export_dir=settings.export_dir,
        pause_threshold_seconds=settings.pause_question_threshold_ms / 1000,
    )

    context = AppContext(
        settings=settings,
        session_service=session_service,
        transcription_service=transcription_service,
        assistant_service=assistant_service,
        translation_service=translation_service,
        export_service=export_service,
        ollama_client=ollama,
        audio_connections=audio_connections,
        event_broadcaster=event_broadcaster,
    )

    app = FastAPI(title="SpeakAssist Backend", version="0.1.0")
    app.state.context = context
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=ALLOWED_ORIGIN_REGEX,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        allow_credentials=False,
    )
    register_exception_handlers(app)

    app.include_router(sessions.router, prefix=API_PREFIX)
    app.include_router(models.router, prefix=API_PREFIX)
    app.include_router(config.router, prefix=API_PREFIX)
    app.include_router(websocket.router, prefix=API_PREFIX)
    return app


app = create_app()
