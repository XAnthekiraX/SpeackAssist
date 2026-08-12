"""Google Translate HTTP client (free web endpoint).

Contract in docs/backend/INTEGRATIONS.md:

- ``GET /translate_a/single`` with ``client=gtx`` translates bubble text to
  Spanish. This is the same public (unofficial) endpoint used by
  ``translate-shell``/``trans`` (see the Text-Translate reference repo).
- ``sl`` carries the Whisper-detected source language when known; ``auto``
  otherwise. ``tl`` is always ``es`` (the translation target is Spanish).
- Timeout: 10 seconds. Retries: 1 attempt with a 0.2s delay, only for
  transport failures and HTTP 5xx (4xx, including rate limits, is not
  retried). Failures raise the underlying ``httpx`` exception; the
  TranslationService logs them at ``warning`` and emits no event, so the
  session keeps running.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

DEFAULT_BASE_URL = "https://translate.googleapis.com"
TRANSLATE_PATH = "/translate_a/single"
TRANSLATE_TIMEOUT_SECONDS = 10.0
TRANSLATE_RETRIES = 1
RETRY_DELAY_SECONDS = 0.2
# The unofficial endpoint can reject bare library requests; send a browser UA
# (same defensive header translate-shell uses).
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)


class GoogleTranslateClient:
    """Async client for the Google Translate free web endpoint."""

    def __init__(self, base_url: str = DEFAULT_BASE_URL) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            headers={"User-Agent": USER_AGENT},
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def translate(
        self,
        text: str,
        target_language: str = "es",
        source_language: str | None = None,
    ) -> str:
        """Translate ``text`` into ``target_language``.

        ``source_language`` maps to the ``sl`` query parameter when known
        (Whisper detected it); ``auto`` otherwise. Whitespace-only text
        returns ``""`` without any request. Returns the joined translated
        fragments, or an empty string when the payload carries no translation.
        Raises the underlying ``httpx`` exception on failure.
        """
        if not text.strip():
            return ""
        params = {
            "client": "gtx",
            "sl": source_language or "auto",
            "tl": target_language,
            "dt": "t",
            "q": text,
        }
        last_exc: Exception | None = None
        for attempt in range(TRANSLATE_RETRIES + 1):
            try:
                response = await self._client.get(
                    TRANSLATE_PATH,
                    params=params,
                    timeout=TRANSLATE_TIMEOUT_SECONDS,
                )
                if response.status_code >= 500:
                    # Temporary Google-side failure: retryable.
                    raise httpx.HTTPStatusError(
                        "5xx from Google Translate", request=response.request, response=response
                    )
                response.raise_for_status()
                return self._parse_response(response.json())
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code < 500 or attempt == TRANSLATE_RETRIES:
                    raise
                last_exc = exc
                await asyncio.sleep(RETRY_DELAY_SECONDS)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                if attempt < TRANSLATE_RETRIES:
                    await asyncio.sleep(RETRY_DELAY_SECONDS)
        # Only reachable when every retryable attempt failed.
        raise last_exc

    @staticmethod
    def _parse_response(payload: Any) -> str:
        """Join the translated fragments of the ``dt=t`` JSON response.

        Shape: ``[[["translated", "original", ...], ...], null, "en", ...]``.
        """
        sentences = payload[0] if isinstance(payload, list) and payload else None
        if not isinstance(sentences, list):
            return ""
        parts: list[str] = []
        for item in sentences:
            if isinstance(item, list) and item and isinstance(item[0], str):
                parts.append(item[0])
        return "".join(parts).strip()
