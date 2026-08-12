"""Ollama HTTP client.

Contract in docs/backend/INTEGRATIONS.md:

- ``GET /api/tags`` lists installed models (timeout 10s).
- ``POST /api/chat`` generates a Suggested Answer (timeout 60s, 2 retries
  with exponential backoff 1s/2s, retries only for transport failures and
  HTTP 5xx).
- HTTP 404 for an unknown model maps to ``MODEL_NOT_FOUND``.
- Connection refusal maps to ``OLLAMA_UNAVAILABLE``.
- Timeout maps to ``OLLAMA_TIMEOUT``.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any

import httpx

from speakassist.domain.errors import (
    ModelNotFoundError,
    OllamaTimeoutError,
    OllamaUnavailableError,
)
from speakassist.logging.json_formatter import EVENT_OLLAMA_UNAVAILABLE

logger = logging.getLogger("speakassist.infrastructure.ollama")

TAGS_TIMEOUT_SECONDS = 10.0
CHAT_TIMEOUT_SECONDS = 60.0
CHAT_RETRIES = 2
BACKOFF_DELAYS = (1.0, 2.0)
CHAT_KEEP_ALIVE = "5m"
CHAT_TEMPERATURE = 0.3
CHAT_NUM_PREDICT = 500


@dataclass(frozen=True)
class OllamaModel:
    """A model entry returned by ``GET /api/tags``."""

    name: str
    size_bytes: int
    family: str
    modified_at: str


class OllamaClient:
    """Async client for the Ollama HTTP API."""

    def __init__(self, base_url: str) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(base_url=self._base_url)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def list_models(self) -> list[OllamaModel]:
        """Proxy ``GET /api/tags``. Failure maps to ``OLLAMA_UNAVAILABLE``."""
        try:
            response = await self._client.get("/api/tags", timeout=TAGS_TIMEOUT_SECONDS)
            response.raise_for_status()
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            logger.warning(
                "Ollama list_models failed",
                extra={"event": EVENT_OLLAMA_UNAVAILABLE, "session_id": None, "extra": {"reason": str(exc)}},
            )
            raise OllamaUnavailableError() from exc
        except httpx.HTTPStatusError as exc:
            logger.warning(
                "Ollama list_models returned an error status",
                extra={"event": EVENT_OLLAMA_UNAVAILABLE, "session_id": None, "extra": {"status": exc.response.status_code}},
            )
            raise OllamaUnavailableError() from exc
        return self._parse_models(response.json())

    @staticmethod
    def _parse_models(payload: dict[str, Any]) -> list[OllamaModel]:
        models: list[OllamaModel] = []
        for item in payload.get("models", []):
            details = item.get("details") or {}
            models.append(
                OllamaModel(
                    name=item.get("name", ""),
                    size_bytes=int(item.get("size", 0)),
                    family=details.get("family", ""),
                    modified_at=item.get("modified_at", ""),
                )
            )
        return models

    async def generate(self, model: str, prompt: str, num_predict: int = CHAT_NUM_PREDICT) -> str:
        """Generate a chat completion. Returns the assistant message content.

        ``num_predict`` caps the output tokens; callers translating a whole
        transcript pass a larger budget. Retries up to 2 times (backoff
        1s/2s) on transport errors and HTTP 5xx. Raises the documented domain
        errors otherwise.
        """
        body = {
            "model": model,
            "stream": False,
            "messages": [{"role": "user", "content": prompt}],
            "options": {"temperature": CHAT_TEMPERATURE, "num_predict": num_predict},
            "keep_alive": CHAT_KEEP_ALIVE,
        }
        attempts = CHAT_RETRIES + 1
        last_exc: Exception | None = None
        for attempt in range(attempts):
            try:
                response = await self._client.post("/api/chat", json=body, timeout=CHAT_TIMEOUT_SECONDS)
                if response.status_code == 404:
                    raise ModelNotFoundError()
                if response.status_code >= 500:
                    raise httpx.HTTPStatusError(
                        "5xx from Ollama", request=response.request, response=response
                    )
                response.raise_for_status()
                data = response.json()
                return data["message"]["content"]
            except ModelNotFoundError:
                raise
            except httpx.TimeoutException as exc:
                logger.warning("Ollama chat timed out", extra={"session_id": None})
                raise OllamaTimeoutError() from exc
            except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                last_exc = exc
                if attempt < attempts - 1:
                    await asyncio.sleep(BACKOFF_DELAYS[attempt])
        logger.warning(
            "Ollama chat is unreachable",
            extra={"event": EVENT_OLLAMA_UNAVAILABLE, "session_id": None, "extra": {"reason": str(last_exc)}},
        )
        raise OllamaUnavailableError() from last_exc
