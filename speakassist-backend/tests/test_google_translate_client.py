"""Unit tests for the Google Translate client (docs/backend/INTEGRATIONS.md).

The free web endpoint is mocked with respx; no real Google service is
contacted.
"""

from __future__ import annotations

import httpx
import pytest

from speakassist.infrastructure.google_translate_client import GoogleTranslateClient

GOOGLE_URL = "https://mock-google"
GOOGLE_ROUTE = rf"^{GOOGLE_URL}/translate_a/single.*"

PAYLOAD_SINGLE = [[["Hola.", "Hello.", None, None, 1]], None, "en", None]
PAYLOAD_MULTI = [
    [["Cuéntame ", "Tell me ", None, None, 1], ["sobre ti.", "about you.", None, None, 2]],
    None,
    "en",
    None,
]


@pytest.fixture()
def client() -> GoogleTranslateClient:
    return GoogleTranslateClient(GOOGLE_URL)


@pytest.mark.asyncio
async def test_translate_returns_joined_fragments(client, respx_mock):
    respx_mock.get(url__regex=GOOGLE_ROUTE).mock(return_value=httpx.Response(200, json=PAYLOAD_MULTI))
    assert await client.translate("Tell me about you.", source_language="en") == "Cuéntame sobre ti."


@pytest.mark.asyncio
async def test_translate_passes_source_target_and_text(client, respx_mock):
    route = respx_mock.get(url__regex=GOOGLE_ROUTE).mock(return_value=httpx.Response(200, json=PAYLOAD_SINGLE))
    await client.translate("Olá.", target_language="es", source_language="pt")

    url = str(route.calls.last.request.url)
    assert "sl=pt" in url
    assert "tl=es" in url
    assert "q=Ol%C3%A1." in url


@pytest.mark.asyncio
async def test_translate_uses_auto_source_when_unknown(client, respx_mock):
    route = respx_mock.get(url__regex=GOOGLE_ROUTE).mock(return_value=httpx.Response(200, json=PAYLOAD_SINGLE))
    await client.translate("Hello.")

    url = str(route.calls.last.request.url)
    assert "sl=auto" in url
    assert "tl=es" in url


@pytest.mark.asyncio
async def test_translate_returns_empty_string_for_empty_payload(client, respx_mock):
    respx_mock.get(url__regex=GOOGLE_ROUTE).mock(return_value=httpx.Response(200, json=[]))
    assert await client.translate("Hello.") == ""


@pytest.mark.asyncio
async def test_translate_skips_whitespace_only_text(client, respx_mock):
    route = respx_mock.get(url__regex=GOOGLE_ROUTE).mock(return_value=httpx.Response(200, json=PAYLOAD_SINGLE))
    assert await client.translate("   ") == ""
    assert len(route.calls) == 0


@pytest.mark.asyncio
async def test_translate_retries_once_on_transport_error(client, respx_mock):
    route = respx_mock.get(url__regex=GOOGLE_ROUTE).mock(
        side_effect=[httpx.ConnectError("boom"), httpx.Response(200, json=PAYLOAD_SINGLE)]
    )
    assert await client.translate("Hello.") == "Hola."
    assert len(route.calls) == 2


@pytest.mark.asyncio
async def test_translate_retries_once_on_5xx(client, respx_mock):
    route = respx_mock.get(url__regex=GOOGLE_ROUTE).mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json=PAYLOAD_SINGLE)]
    )
    assert await client.translate("Hello.") == "Hola."
    assert len(route.calls) == 2


@pytest.mark.asyncio
async def test_translate_does_not_retry_4xx(client, respx_mock):
    route = respx_mock.get(url__regex=GOOGLE_ROUTE).mock(return_value=httpx.Response(429))
    with pytest.raises(httpx.HTTPStatusError):
        await client.translate("Hello.")
    assert len(route.calls) == 1


@pytest.mark.asyncio
async def test_translate_propagates_http_status_error(client, respx_mock):
    respx_mock.get(url__regex=GOOGLE_ROUTE).mock(return_value=httpx.Response(429))
    with pytest.raises(httpx.HTTPStatusError):
        await client.translate("Hello.")


@pytest.mark.asyncio
async def test_translate_propagates_transport_error(client, respx_mock):
    respx_mock.get(url__regex=GOOGLE_ROUTE).mock(side_effect=httpx.ConnectError("refused"))
    with pytest.raises(httpx.ConnectError):
        await client.translate("Hello.")
