"""Pydantic schema for the models endpoint (docs/backend/DTOs.md)."""

from __future__ import annotations

from pydantic import BaseModel


class ModelInfo(BaseModel):
    """Item of ``GET /api/v1/models``."""

    name: str
    size_bytes: int
    family: str
    modified_at: str
