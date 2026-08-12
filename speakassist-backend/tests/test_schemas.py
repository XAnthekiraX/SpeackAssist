"""Schema validation tests (docs/backend/VALIDATIONS.md)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from speakassist.api.schemas.session import SessionCreateRequest


def _valid() -> dict:
    return {
        "pre_session_context": "Backend Node.js interview.",
        "language": "en",
        "model": "qwen2.5:7b",
    }


def test_valid_request():
    body = SessionCreateRequest(**_valid())
    assert body.pre_session_context == "Backend Node.js interview."
    assert body.language == "en"
    assert body.model == "qwen2.5:7b"


def test_pre_session_context_optional():
    body = SessionCreateRequest(language=None, model="m")
    assert body.pre_session_context == ""


def test_pre_session_context_trimmed():
    body = SessionCreateRequest(pre_session_context="  hello  ", language=None, model="m")
    assert body.pre_session_context == "hello"


def test_pre_session_context_empty_after_trim_allowed():
    body = SessionCreateRequest(pre_session_context="   ", language=None, model="m")
    assert body.pre_session_context == ""


def test_pre_session_context_too_long_rejected():
    with pytest.raises(ValidationError):
        SessionCreateRequest(pre_session_context="x" * 10001, language=None, model="m")


def test_pre_session_context_10000_allowed():
    body = SessionCreateRequest(pre_session_context="x" * 10000, language=None, model="m")
    assert len(body.pre_session_context) == 10000


def test_language_optional_and_nullable():
    assert SessionCreateRequest(**_valid()).language == "en"
    assert SessionCreateRequest(pre_session_context="c", language=None, model="m").language is None


@pytest.mark.parametrize("language", ["fr", "es", "auto", "EN"])
def test_language_unknown_rejected(language):
    with pytest.raises(ValidationError):
        SessionCreateRequest(pre_session_context="c", language=language, model="m")


def test_language_empty_string_rejected():
    with pytest.raises(ValidationError):
        SessionCreateRequest(pre_session_context="c", language="", model="m")


def test_answer_level_optional_and_nullable():
    assert SessionCreateRequest(**_valid()).answer_level is None
    assert SessionCreateRequest(pre_session_context="c", language=None, model="m", answer_level=None).answer_level is None


@pytest.mark.parametrize("level", ["a1", "a2", "b1", "b2", "c1", "c2"])
def test_answer_level_valid_values_accepted(level):
    body = SessionCreateRequest(pre_session_context="c", language=None, model="m", answer_level=level)
    assert body.answer_level == level


def test_answer_level_case_and_whitespace_normalized():
    body = SessionCreateRequest(pre_session_context="c", language=None, model="m", answer_level=" B1 ")
    assert body.answer_level == "b1"


@pytest.mark.parametrize("level", ["a0", "c3", "beginner", "A1+", "intermedio"])
def test_answer_level_unknown_rejected(level):
    with pytest.raises(ValidationError):
        SessionCreateRequest(pre_session_context="c", language=None, model="m", answer_level=level)


def test_answer_level_empty_string_rejected():
    with pytest.raises(ValidationError):
        SessionCreateRequest(pre_session_context="c", language=None, model="m", answer_level="")


def test_model_required():
    with pytest.raises(ValidationError):
        SessionCreateRequest(pre_session_context="c", language=None)


def test_model_trimmed():
    body = SessionCreateRequest(pre_session_context="c", language=None, model="  qwen2.5:7b  ")
    assert body.model == "qwen2.5:7b"


def test_model_empty_after_trim_rejected():
    with pytest.raises(ValidationError):
        SessionCreateRequest(pre_session_context="c", language=None, model="   ")


@pytest.mark.parametrize(
    "model",
    [
        "x" * 101,
        "bad model",
        "model;rm -rf",
        "a/b:c.d-e$",
        "model@1",
    ],
)
def test_model_invalid_pattern_rejected(model):
    with pytest.raises(ValidationError):
        SessionCreateRequest(pre_session_context="c", language=None, model=model)


@pytest.mark.parametrize(
    "model",
    ["qwen2.5:7b", "llama3.2", "deepseek-r1:14b", "codellama:7b-instruct", "a/b", "model_1"],
)
def test_model_valid_patterns_accepted(model):
    body = SessionCreateRequest(pre_session_context="c", language=None, model=model)
    assert body.model == model


def test_unknown_extra_fields_rejected():
    with pytest.raises(ValidationError):
        SessionCreateRequest(**_valid(), extra_field="nope")
