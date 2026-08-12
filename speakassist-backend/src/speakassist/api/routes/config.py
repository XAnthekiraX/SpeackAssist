"""Config REST endpoint.

Contract in docs/backend/ENDPOINTS.md: ``GET /api/v1/config`` returns
frontend-facing constants (docs/backend/DTOs.md ConfigResponse).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from speakassist.api.schemas.config import ConfigResponse
from speakassist.config import ALLOWED_LANGUAGES

router = APIRouter(prefix="/config", tags=["config"])


@router.get("", response_model=ConfigResponse)
async def get_config(request: Request) -> ConfigResponse:
    ctx: Any = request.app.state.context
    return ConfigResponse(
        allowed_languages=ALLOWED_LANGUAGES,
        max_context_questions=ctx.settings.max_context_questions,
    )
