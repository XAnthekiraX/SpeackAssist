"""Shared pytest fixtures."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from speakassist.config import Settings
from speakassist.domain.errors import TranscriptionError
from speakassist.infrastructure.google_translate_client import GoogleTranslateClient
from speakassist.infrastructure.ollama_client import OllamaClient
from speakassist.infrastructure.whisper_engine import WhisperSegment
from speakassist.main import create_app

OLLAMA_URL = "http://mock-ollama:11434"
GOOGLE_URL = "https://mock-google"

# Google Translate ``dt=t`` payload shape: [[[translated, original, ...], ...], ...].
GOOGLE_TRANSLATE_PAYLOAD = [
    [["Cuéntame sobre tu experiencia con Node.js.", "Tell me about your experience with Node.js.", None, None, 1]],
    None,
    "en",
    None,
]

MODELS_PAYLOAD = {
    "models": [
        {
            "name": "qwen2.5:7b",
            "size": 4683679132,
            "modified_at": "2026-07-01T10:00:00Z",
            "details": {"family": "qwen2"},
        }
    ]
}

CHAT_PAYLOAD = {
    "message": {
        "content": (
            "TRANSLATION: Cuéntame sobre tu experiencia con Node.js.\n"
            "ANSWER: I have five years of experience building Node.js backends with REST APIs and NestJS.\n"
            "ANSWER TRANSLATION: Tengo cinco años de experiencia construyendo backends de Node.js con APIs REST y NestJS."
        )
    }
}

TRANSLATION_CHAT_PAYLOAD = {
    "message": {
        "content": "TRANSLATION: Cuéntame sobre tu experiencia con Node.js."
    }
}


class FakeWhisper:
    """Returns fixed segments with a 2s pause for question detection."""

    def __init__(
        self,
        segments: list[WhisperSegment] | None = None,
        language: str = "en",
    ) -> None:
        self._segments = segments or [
            WhisperSegment(text="Tell me about your experience with Node.js.", start=0.0, end=3.0),
            WhisperSegment(text="I have five years of experience.", start=5.0, end=7.0),
        ]
        self._language = language

    def transcribe(self, audio: bytes, language: str | None) -> tuple[list[WhisperSegment], str]:
        return self._segments, self._language


class StepwiseWhisper:
    """Returns a different segment list per call, like real per-chunk audio."""

    def __init__(self, steps: list[list[WhisperSegment]], language: str = "en") -> None:
        self._steps = steps
        self._language = language
        self._calls = 0

    def transcribe(self, audio: bytes, language: str | None) -> tuple[list[WhisperSegment], str]:
        index = min(self._calls, len(self._steps) - 1)
        self._calls += 1
        return self._steps[index], self._language


class FlakyWhisper:
    """Raises a TranscriptionError on the first chunk, then works."""

    def __init__(self, segments: list[WhisperSegment] | None = None, language: str = "en") -> None:
        self._segments = segments or [WhisperSegment(text="Recovered segment.", start=0.0, end=1.0)]
        self._language = language
        self._calls = 0

    def transcribe(self, audio: bytes, language: str | None) -> tuple[list[WhisperSegment], str]:
        self._calls += 1
        if self._calls == 1:
            raise TranscriptionError()
        return self._segments, self._language


@pytest.fixture()
def fake_whisper() -> FakeWhisper:
    return FakeWhisper()


@pytest.fixture()
def client(fake_whisper, tmp_path) -> TestClient:
    """App with a fake Whisper engine, an Ollama client, and a Google Translate client pointed at the mocks."""
    settings = Settings(export_dir=str(tmp_path))
    ollama_client = OllamaClient(OLLAMA_URL)
    translation_client = GoogleTranslateClient(GOOGLE_URL)
    app = create_app(
        settings=settings,
        whisper_engine=fake_whisper,
        ollama_client=ollama_client,
        translation_client=translation_client,
    )
    return TestClient(app)


@pytest.fixture()
def client_stepwise(tmp_path) -> TestClient:
    """App whose Whisper returns per-chunk segments (pause crosses chunks)."""
    whisper = StepwiseWhisper(
        steps=[
            [WhisperSegment(text="Tell me about your experience with Node.js.", start=0.2, end=1.2)],
            [WhisperSegment(text="I have five years of experience.", start=0.9, end=1.5)],
        ]
    )
    settings = Settings(export_dir=str(tmp_path))
    ollama_client = OllamaClient(OLLAMA_URL)
    translation_client = GoogleTranslateClient(GOOGLE_URL)
    app = create_app(
        settings=settings,
        whisper_engine=whisper,
        ollama_client=ollama_client,
        translation_client=translation_client,
    )
    return TestClient(app)


@pytest.fixture()
def client_flaky(tmp_path) -> TestClient:
    """App whose Whisper raises TranscriptionError on the first chunk."""
    ollama_client = OllamaClient(OLLAMA_URL)
    translation_client = GoogleTranslateClient(GOOGLE_URL)
    settings = Settings(export_dir=str(tmp_path))
    app = create_app(
        settings=settings,
        whisper_engine=FlakyWhisper(),
        ollama_client=ollama_client,
        translation_client=translation_client,
    )
    return TestClient(app)


@pytest.fixture()
def mock_ollama_models(respx_mock):
    route = respx_mock.get(f"{OLLAMA_URL}/api/tags").mock(return_value=__import__("httpx").Response(200, json=MODELS_PAYLOAD))
    return route


@pytest.fixture()
def mock_ollama_chat(respx_mock):
    route = respx_mock.post(f"{OLLAMA_URL}/api/chat").mock(
        return_value=__import__("httpx").Response(200, json=CHAT_PAYLOAD)
    )
    return route


@pytest.fixture()
def mock_google_translate(respx_mock):
    route = respx_mock.get(url__regex=rf"^{GOOGLE_URL}/translate_a/single.*").mock(
        return_value=__import__("httpx").Response(200, json=GOOGLE_TRANSLATE_PAYLOAD)
    )
    return route
