"""Unit tests for the Ollama HTTP client (docs/backend/INTEGRATIONS.md)."""

from __future__ import annotations

import httpx
import pytest

from speakassist.domain.errors import (
    ModelNotFoundError,
    OllamaTimeoutError,
    OllamaUnavailableError,
)
from speakassist.infrastructure.ollama_client import OllamaClient

BASE_URL = "http://127.0.0.1:11434"


@pytest.mark.asyncio
async def test_list_models_parses_tags(respx_mock):
    respx_mock.get(f"{BASE_URL}/api/tags").mock(
        return_value=httpx.Response(
            200,
            json={
                "models": [
                    {
                        "name": "qwen2.5:7b",
                        "size": 4683679132,
                        "modified_at": "2026-07-01T10:00:00Z",
                        "details": {"family": "qwen2"},
                    }
                ]
            },
        )
    )
    client = OllamaClient(BASE_URL)
    models = await client.list_models()
    assert len(models) == 1
    assert models[0].name == "qwen2.5:7b"
    assert models[0].size_bytes == 4683679132
    assert models[0].family == "qwen2"
    assert models[0].modified_at == "2026-07-01T10:00:00Z"


@pytest.mark.asyncio
async def test_list_models_connection_refused_is_unavailable(respx_mock):
    respx_mock.get(f"{BASE_URL}/api/tags").mock(side_effect=httpx.ConnectError("refused"))
    client = OllamaClient(BASE_URL)
    with pytest.raises(OllamaUnavailableError):
        await client.list_models()


@pytest.mark.asyncio
async def test_list_models_http_error_is_unavailable(respx_mock):
    respx_mock.get(f"{BASE_URL}/api/tags").mock(return_value=httpx.Response(500))
    client = OllamaClient(BASE_URL)
    with pytest.raises(OllamaUnavailableError):
        await client.list_models()


@pytest.mark.asyncio
async def test_generate_returns_content(respx_mock):
    route = respx_mock.post(f"{BASE_URL}/api/chat").mock(
        return_value=httpx.Response(200, json={"message": {"content": "TRANSLATION: Hola\nKEY POINTS:\n- a"}})
    )
    client = OllamaClient(BASE_URL)
    content = await client.generate("qwen2.5:7b", "prompt")
    assert content == "TRANSLATION: Hola\nKEY POINTS:\n- a"
    request_body = route.calls.last.request.content
    assert b'"stream":false' in request_body
    assert b'"temperature":0.3' in request_body
    assert b'"num_predict":500' in request_body
    assert b'"keep_alive":"5m"' in request_body


@pytest.mark.asyncio
async def test_generate_unknown_model_raises_model_not_found(respx_mock):
    respx_mock.post(f"{BASE_URL}/api/chat").mock(return_value=httpx.Response(404))
    client = OllamaClient(BASE_URL)
    with pytest.raises(ModelNotFoundError):
        await client.generate("unknown", "prompt")


@pytest.mark.asyncio
async def test_generate_retries_on_5xx_then_unavailable(respx_mock):
    route = respx_mock.post(f"{BASE_URL}/api/chat").mock(
        side_effect=[httpx.Response(503), httpx.Response(503), httpx.Response(503)]
    )
    client = OllamaClient(BASE_URL)
    with pytest.raises(OllamaUnavailableError):
        await client.generate("qwen2.5:7b", "prompt")
    assert len(route.calls) == 3


@pytest.mark.asyncio
async def test_generate_recovers_after_5xx(respx_mock):
    route = respx_mock.post(f"{BASE_URL}/api/chat").mock(
        side_effect=[
            httpx.Response(503),
            httpx.Response(200, json={"message": {"content": "TRANSLATION: Hola\nKEY POINTS:\n- a"}}),
        ]
    )
    client = OllamaClient(BASE_URL)
    content = await client.generate("qwen2.5:7b", "prompt")
    assert "TRANSLATION:" in content
    assert len(route.calls) == 2


@pytest.mark.asyncio
async def test_generate_timeout_raises_timeout(respx_mock):
    respx_mock.post(f"{BASE_URL}/api/chat").mock(side_effect=httpx.ReadTimeout("slow"))
    client = OllamaClient(BASE_URL)
    with pytest.raises(OllamaTimeoutError):
        await client.generate("qwen2.5:7b", "prompt")
