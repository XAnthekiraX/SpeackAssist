"""Unit tests for config startup validation (docs/backend/TESTING.md)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from speakassist.config import Settings


def test_defaults():
    settings = Settings()
    assert settings.ollama_base_url == "http://127.0.0.1:11434"
    assert settings.whisper_model_size == "small"
    assert settings.port == 8000
    assert settings.log_level == "info"
    assert settings.export_dir == str(Path.home() / ".local" / "share" / "speakassist" / "exports")
    assert settings.max_context_questions == 5
    assert settings.pause_question_threshold_ms == 1500
    assert settings.min_question_length == 2


def test_export_dir_expands_home():
    settings = Settings(export_dir="~/speakassist-exports")
    assert settings.export_dir == str(Path.home() / "speakassist-exports")


def test_export_dir_absolute_path_is_kept():
    settings = Settings(export_dir="/tmp/speakassist-exports")
    assert settings.export_dir == "/tmp/speakassist-exports"


def test_ollama_base_url_trailing_slash_is_stripped():
    settings = Settings(ollama_base_url="http://127.0.0.1:11434/")
    assert settings.ollama_base_url == "http://127.0.0.1:11434"


@pytest.mark.parametrize(
    "invalid",
    [
        {"port": 0},
        {"port": 65536},
        {"port": -1},
    ],
)
def test_invalid_port_rejected(invalid):
    with pytest.raises(ValidationError):
        Settings(**invalid)


@pytest.mark.parametrize("level", ["debug", "info", "warning", "error"])
def test_valid_log_levels(level):
    assert Settings(log_level=level).log_level == level


def test_log_level_is_normalized():
    assert Settings(log_level="INFO").log_level == "info"


@pytest.mark.parametrize("invalid", ["trace", ""])
def test_invalid_log_level_rejected(invalid):
    with pytest.raises(ValidationError):
        Settings(log_level=invalid)


def test_invalid_max_context_questions_rejected():
    with pytest.raises(ValidationError):
        Settings(max_context_questions=0)
    with pytest.raises(ValidationError):
        Settings(max_context_questions=-3)


def test_invalid_pause_threshold_rejected():
    with pytest.raises(ValidationError):
        Settings(pause_question_threshold_ms=-1)


def test_invalid_min_question_length_rejected():
    with pytest.raises(ValidationError):
        Settings(min_question_length=0)


def test_invalid_whisper_model_size_rejected():
    with pytest.raises(ValidationError):
        Settings(whisper_model_size="  ")


def test_invalid_ollama_base_url_rejected():
    with pytest.raises(ValidationError):
        Settings(ollama_base_url="localhost:11434")


def test_invalid_export_dir_rejected():
    with pytest.raises(ValidationError):
        Settings(export_dir="")
