"""CORS contract tests (docs/backend/SECURITY.md, docs/frontend/API.md).

The Tauri webview uses the custom protocol origin ``tauri://localhost`` in
production, so the backend MUST allow it. The app runs the backend as a
sidecar on loopback; the contract itself is unchanged.
"""

from __future__ import annotations

TAURI_ORIGIN = "tauri://localhost"


def test_tauri_origin_is_allowed(client):
    response = client.get("/api/v1/config", headers={"Origin": TAURI_ORIGIN})
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == TAURI_ORIGIN


def test_loopback_origins_are_allowed(client):
    for origin in ("http://localhost:1420", "http://127.0.0.1:1420"):
        response = client.get("/api/v1/config", headers={"Origin": origin})
        assert response.headers["access-control-allow-origin"] == origin


def test_unknown_origin_is_not_allowed(client):
    response = client.get("/api/v1/config", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in response.headers


def test_preflight_allows_post_with_json_body(client):
    response = client.options(
        "/api/v1/sessions",
        headers={
            "Origin": TAURI_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == TAURI_ORIGIN
    assert "POST" in response.headers["access-control-allow-methods"]
    assert "content-type" in response.headers["access-control-allow-headers"].lower()
