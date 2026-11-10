"""Application configuration.

All configuration is read from environment variables and validated at
startup. See docs/backend/DEPLOYMENT.md for the full contract.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Frontend-facing constants defined in docs/backend/DTOs.md (ConfigResponse).
ALLOWED_LANGUAGES: list[str] = ["en", "pt"]

LOG_LEVELS: tuple[str, ...] = ("debug", "info", "warning", "error")

# Markdown exports live in the user data directory, outside the packaged
# sidecar artifact (docs/backend/DEPLOYMENT.md).
DEFAULT_EXPORT_DIR = "~/.local/share/speakassist/exports"


class Settings(BaseSettings):
    """Environment-driven settings validated at startup."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    ollama_base_url: str = Field(default="http://127.0.0.1:11434", description="Ollama HTTP endpoint")
    whisper_model_size: str = Field(default="small", description="faster-whisper model size")
    port: int = Field(default=8000, description="Backend HTTP port")
    log_level: str = Field(default="info", description="Logging level")
    export_dir: str = Field(default=DEFAULT_EXPORT_DIR, description="Markdown output directory")
    max_context_questions: int = Field(default=5, description="History window size")
    pause_question_threshold_ms: int = Field(default=1500, description="Silence that ends a potential question segment")
    min_question_length: int = Field(default=2, description="Minimum words for a question")

    @field_validator("port")
    @classmethod
    def validate_port(cls, value: int) -> int:
        if not 1 <= value <= 65535:
            raise ValueError("PORT must be between 1 and 65535")
        return value

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        level = value.strip().lower()
        if level not in LOG_LEVELS:
            raise ValueError(f"LOG_LEVEL must be one of: {', '.join(LOG_LEVELS)}")
        return level

    @field_validator("max_context_questions")
    @classmethod
    def validate_max_context_questions(cls, value: int) -> int:
        if value < 1:
            raise ValueError("MAX_CONTEXT_QUESTIONS must be at least 1")
        return value

    @field_validator("pause_question_threshold_ms")
    @classmethod
    def validate_pause_threshold(cls, value: int) -> int:
        if value < 0:
            raise ValueError("PAUSE_QUESTION_THRESHOLD_MS must be a non-negative integer")
        return value

    @field_validator("min_question_length")
    @classmethod
    def validate_min_question_length(cls, value: int) -> int:
        if value < 1:
            raise ValueError("MIN_QUESTION_LENGTH must be at least 1")
        return value

    @field_validator("whisper_model_size")
    @classmethod
    def validate_whisper_model_size(cls, value: str) -> str:
        size = value.strip().lower()
        if not size:
            raise ValueError("WHISPER_MODEL_SIZE must not be empty")
        return size

    @field_validator("ollama_base_url")
    @classmethod
    def validate_ollama_base_url(cls, value: str) -> str:
        url = value.strip().rstrip("/")
        if not url.startswith(("http://", "https://")):
            raise ValueError("OLLAMA_BASE_URL must start with http:// or https://")
        return url

    @field_validator("export_dir")
    @classmethod
    def validate_export_dir(cls, value: str) -> str:
        path = value.strip()
        if not path:
            raise ValueError("EXPORT_DIR must not be empty")
        # ``export_path`` in docs/backend/DTOs.md is an absolute host path.
        return str(Path(path).expanduser())
