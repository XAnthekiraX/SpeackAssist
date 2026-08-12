"""Session REST endpoints.

Contract in docs/backend/ENDPOINTS.md:

- ``POST /api/v1/sessions`` -> 201 SessionStatusResponse
- ``GET /api/v1/sessions/{session_id}`` -> 200 SessionStatusResponse
- ``POST /api/v1/sessions/{session_id}/stop`` -> 200 SessionStatusResponse
- ``POST /api/v1/sessions/{session_id}/export`` -> 200 ExportResponse
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Request, status

from speakassist.api.schemas.session import (
    ExportResponse,
    SessionCreateRequest,
    SessionStatusResponse,
    SpeakerRequest,
    TranslationModeRequest,
)
from speakassist.domain.errors import (
    ModelNotFoundError,
    NoInterviewerSegmentError,
    SessionNotActiveError,
)
from speakassist.domain.models import SESSION_STATUS_ACTIVE, SPEAKER_USER

router = APIRouter(prefix="/sessions", tags=["sessions"])

# Bounded wait for the transcription backlog (toggle/stop) and the translation
# queue (stop/WS close): the workers are fast serialized consumers, so this
# only caps pathological cases (audio still arriving mid-flush).
TURN_DRAIN_TIMEOUT_SECONDS = 10.0


def _context(request: Request) -> Any:
    return request.app.state.context


@router.post("", response_model=SessionStatusResponse, status_code=status.HTTP_201_CREATED)
async def create_session(body: SessionCreateRequest, request: Request) -> dict:
    ctx = _context(request)
    # Model existence is validated against GET /api/v1/models (VALIDATIONS.md).
    models = await ctx.ollama_client.list_models()
    if not any(model.name == body.model for model in models):
        raise ModelNotFoundError()
    session = ctx.session_service.create_session(
        pre_session_context=body.pre_session_context,
        language=body.language,
        model=body.model,
        answer_level=body.answer_level,
    )
    return session.to_status()


@router.get("/{session_id}", response_model=SessionStatusResponse)
async def get_session(session_id: uuid.UUID, request: Request) -> dict:
    ctx = _context(request)
    session = ctx.session_service.get_session(str(session_id))
    return session.to_status()


@router.post("/{session_id}/stop", response_model=SessionStatusResponse)
async def stop_session(session_id: uuid.UUID, request: Request) -> dict:
    ctx = _context(request)
    # Translate the final bubble BEFORE the session ends: drain the audio
    # backlog, finalize the current turn, and let the translation worker
    # finish, so in "latest" mode the last bubble is not dropped by the
    # teardown (and is persisted for the Markdown export).
    await ctx.transcription_service.flush(str(session_id), timeout_seconds=TURN_DRAIN_TIMEOUT_SECONDS)
    ctx.translation_service.on_turn_end(str(session_id))
    await ctx.translation_service.wait_idle(str(session_id), timeout_seconds=TURN_DRAIN_TIMEOUT_SECONDS)
    session = ctx.session_service.stop_session(str(session_id))
    await ctx.audio_connections.close(str(session_id))
    return session.to_status()


@router.post("/{session_id}/export", response_model=ExportResponse)
async def export_session(session_id: uuid.UUID, request: Request) -> dict:
    ctx = _context(request)
    return ctx.export_service.export(str(session_id))


@router.post("/{session_id}/speaker", response_model=SessionStatusResponse)
async def set_speaker(session_id: uuid.UUID, body: SpeakerRequest, request: Request) -> dict:
    ctx = _context(request)
    # Validate before mutating: a failed toggle must NOT change the speaker mode.
    session = ctx.session_service.get_session(str(session_id))
    if session.status != SESSION_STATUS_ACTIVE:
        raise SessionNotActiveError()
    if body.speaker == SPEAKER_USER and ctx.session_service.last_interviewer_segment(str(session_id)) is None:
        raise NoInterviewerSegmentError()
    session = ctx.session_service.set_speaker(str(session_id), body.speaker)
    # Drain the transcription backlog BEFORE ending the turn: audio received
    # before the toggle must be ingested (tagged with the OLD speaker) so the
    # finished bubble is complete when it is translated (BUSINESS_RULES.md).
    await ctx.transcription_service.flush(str(session_id), timeout_seconds=TURN_DRAIN_TIMEOUT_SECONDS)
    # The toggle ends the previous speaker turn: in "latest" mode the finished
    # bubble is translated now (docs/backend/BUSINESS_RULES.md).
    ctx.translation_service.on_turn_end(str(session_id))
    if body.speaker == SPEAKER_USER:
        ctx.assistant_service.start_generation_for_last_interviewer(str(session_id))
    return session.to_status()


@router.post("/{session_id}/translation-mode", response_model=SessionStatusResponse)
async def set_translation_mode(session_id: uuid.UUID, body: TranslationModeRequest, request: Request) -> dict:
    ctx = _context(request)
    session = ctx.session_service.set_translation_mode(str(session_id), body.mode)
    return session.to_status()
