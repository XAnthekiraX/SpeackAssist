"""Pydantic schema for the config endpoint (docs/backend/DTOs.md)."""

from __future__ import annotations

from pydantic import BaseModel


class ConfigResponse(BaseModel):
    """Response of ``GET /api/v1/config``."""

    allowed_languages: list[str]
    max_context_questions: int
