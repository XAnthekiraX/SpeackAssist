"""Pydantic schemas for session endpoints.

Field rules in docs/backend/VALIDATIONS.md, payload shapes in
docs/backend/DTOs.md.
"""

from __future__ import annotations

import re
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

MODEL_PATTERN = r"^[A-Za-z0-9_:./-]+$"
ALLOWED_LANGUAGES = ("en", "pt")
ALLOWED_SPEAKERS = ("interviewer", "user")
ALLOWED_TRANSLATION_MODES = ("latest", "all")
ALLOWED_ANSWER_LEVELS = ("a1", "a2", "b1", "b2", "c1", "c2")


class SessionCreateRequest(BaseModel):
    """Body of ``POST /api/v1/sessions``."""

    model_config = ConfigDict(extra="forbid")

    # Optional since the overlay lets the user start a session without context.
    pre_session_context: str = Field(default="", max_length=10000)
    language: str | None = None
    answer_level: str | None = None
    model: str = Field(min_length=1, max_length=100)

    @field_validator("pre_session_context")
    @classmethod
    def trim_pre_session_context(cls, value: str) -> str:
        # Empty is allowed: the assistant prompt omits the context block.
        return value.strip()

    @field_validator("model")
    @classmethod
    def trim_and_validate_model(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("model must not be empty after trimming")
        if not re.fullmatch(MODEL_PATTERN, trimmed):
            raise ValueError(f"model must match the pattern {MODEL_PATTERN}")
        return trimmed

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if value == "":
            raise ValueError("language must be null or one of: en, pt")
        if value not in ALLOWED_LANGUAGES:
            raise ValueError("Value must be one of: en, pt.")
        return value

    @field_validator("answer_level")
    @classmethod
    def validate_answer_level(cls, value: str | None) -> str | None:
        if value is None:
            return None
        level = value.strip().lower()
        if not level:
            raise ValueError("answer_level must be null or one of: a1, a2, b1, b2, c1, c2")
        if level not in ALLOWED_ANSWER_LEVELS:
            raise ValueError("Value must be one of: a1, a2, b1, b2, c1, c2.")
        return level


class SpeakerRequest(BaseModel):
    """Body of ``POST /api/v1/sessions/{session_id}/speaker``."""

    model_config = ConfigDict(extra="forbid")

    speaker: str

    @field_validator("speaker")
    @classmethod
    def validate_speaker(cls, value: str) -> str:
        if value not in ALLOWED_SPEAKERS:
            raise ValueError("speaker must be one of: interviewer, user")
        return value


class TranslationModeRequest(BaseModel):
    """Body of ``POST /api/v1/sessions/{session_id}/translation-mode``."""

    model_config = ConfigDict(extra="forbid")

    mode: str

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, value: str) -> str:
        if value not in ALLOWED_TRANSLATION_MODES:
            raise ValueError("mode must be one of: latest, all")
        return value


class SessionStatusResponse(BaseModel):
    """Response of session lifecycle endpoints."""

    session_id: uuid.UUID
    status: str
    start_time: str
    end_time: str | None
    language: str
    model: str
    question_count: int
    segment_count: int


class ExportResponse(BaseModel):
    """Response of ``POST /api/v1/sessions/{session_id}/export``."""

    export_path: str
    file_name: str
