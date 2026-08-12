"""Models REST endpoint.

Contract in docs/backend/ENDPOINTS.md: ``GET /api/v1/models`` returns the
models installed in Ollama, proxied from ``ollama list``.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from speakassist.api.schemas.model import ModelInfo

router = APIRouter(prefix="/models", tags=["models"])


@router.get("", response_model=list[ModelInfo])
async def list_models(request: Request) -> list[ModelInfo]:
    ctx: Any = request.app.state.context
    models = await ctx.ollama_client.list_models()
    return [
        ModelInfo(
            name=model.name,
            size_bytes=model.size_bytes,
            family=model.family,
            modified_at=model.modified_at,
        )
        for model in models
    ]
