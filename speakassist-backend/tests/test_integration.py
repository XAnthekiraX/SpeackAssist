"""Integration tests (docs/backend/TESTING.md).

HTTP layer is exercised through FastAPI TestClient; Ollama is mocked with
respx and Whisper with a fake engine. No real Ollama or Whisper model is
contacted.
"""

from __future__ import annotations

import time

import httpx
import pytest
from starlette.websockets import WebSocketDisconnect

from speakassist.domain.models import SESSION_STATUS_ACTIVE, SESSION_STATUS_ENDED

OLLAMA_URL = "http://mock-ollama:11434"

CREATE_BODY = {
    "pre_session_context": "Backend Node.js interview.",
    "language": "en",
    "model": "qwen2.5:7b",
}


def _create_session(client, mock_ollama_models) -> str:
    response = client.post("/api/v1/sessions", json=CREATE_BODY)
    assert response.status_code == 201, response.text
    return response.json()["session_id"]


# ---------------------------------------------------------------- REST


def test_create_session_returns_201(client, mock_ollama_models):
    response = client.post("/api/v1/sessions", json=CREATE_BODY)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "active"
    assert body["language"] == "en"
    assert body["model"] == "qwen2.5:7b"
    assert body["question_count"] == 0
    assert body["segment_count"] == 0
    assert body["end_time"] is None


def test_create_session_while_active_returns_409(client, mock_ollama_models):
    _create_session(client, mock_ollama_models)
    response = client.post("/api/v1/sessions", json=CREATE_BODY)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SESSION_ALREADY_ACTIVE"


def test_create_session_with_unknown_model_returns_404(client, mock_ollama_models):
    response = client.post(
        "/api/v1/sessions",
        json={**CREATE_BODY, "model": "nonexistent:1b"},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "MODEL_NOT_FOUND"


def test_create_session_with_answer_level_returns_201(client, mock_ollama_models):
    response = client.post(
        "/api/v1/sessions",
        json={**CREATE_BODY, "answer_level": "b1"},
    )
    assert response.status_code == 201
    assert response.json()["status"] == "active"


def test_create_session_with_invalid_answer_level_returns_422(client, mock_ollama_models):
    response = client.post(
        "/api/v1/sessions",
        json={**CREATE_BODY, "answer_level": "advanced"},
    )
    assert response.status_code == 422
    assert "answer_level" in response.json()["error"]["details"]


def test_create_session_validation_errors(client, mock_ollama_models):
    # Empty pre_session_context after trim is allowed (context is optional).
    response = client.post("/api/v1/sessions", json={**CREATE_BODY, "pre_session_context": "   "})
    assert response.status_code == 201
    assert response.json()["status"] == "active"

    # Invalid language.
    response = client.post("/api/v1/sessions", json={**CREATE_BODY, "language": "fr"})
    assert response.status_code == 422
    assert "language" in response.json()["error"]["details"]

    # Empty string language.
    response = client.post("/api/v1/sessions", json={**CREATE_BODY, "language": ""})
    assert response.status_code == 422

    # Invalid model characters.
    response = client.post("/api/v1/sessions", json={**CREATE_BODY, "model": "bad model; rm -rf"})
    assert response.status_code == 422

    # pre_session_context too long.
    response = client.post("/api/v1/sessions", json={**CREATE_BODY, "pre_session_context": "x" * 10001})
    assert response.status_code == 422


def test_get_session_200_then_404(client, mock_ollama_models):
    session_id = _create_session(client, mock_ollama_models)
    response = client.get(f"/api/v1/sessions/{session_id}")
    assert response.status_code == 200
    assert response.json()["session_id"] == session_id

    response = client.get("/api/v1/sessions/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "SESSION_NOT_FOUND"


def test_get_session_invalid_uuid_returns_422(client, mock_ollama_models):
    response = client.get("/api/v1/sessions/not-a-uuid")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_stop_session_200_then_409(client, mock_ollama_models):
    session_id = _create_session(client, mock_ollama_models)
    response = client.post(f"/api/v1/sessions/{session_id}/stop")
    assert response.status_code == 200
    assert response.json()["status"] == SESSION_STATUS_ENDED
    assert response.json()["end_time"] is not None

    response = client.post(f"/api/v1/sessions/{session_id}/stop")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SESSION_NOT_ACTIVE"


def test_export_active_session_returns_409(client, mock_ollama_models):
    session_id = _create_session(client, mock_ollama_models)
    response = client.post(f"/api/v1/sessions/{session_id}/export")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SESSION_NOT_ENDED"


def test_export_ended_session_writes_file(client, mock_ollama_models):
    session_id = _create_session(client, mock_ollama_models)
    client.post(f"/api/v1/sessions/{session_id}/stop")
    response = client.post(f"/api/v1/sessions/{session_id}/export")
    assert response.status_code == 200
    body = response.json()
    assert body["file_name"].startswith("interview-")
    assert body["file_name"].endswith(".md")
    assert body["export_path"].endswith(body["file_name"])


def test_models_endpoint_returns_mocked_models(client, mock_ollama_models):
    response = client.get("/api/v1/models")
    assert response.status_code == 200
    models = response.json()
    assert len(models) == 1
    assert models[0]["name"] == "qwen2.5:7b"
    assert models[0]["size_bytes"] == 4683679132
    assert models[0]["family"] == "qwen2"


def test_models_endpoint_503_when_ollama_down(client, respx_mock):
    respx_mock.get(f"{OLLAMA_URL}/api/tags").mock(side_effect=httpx.ConnectError("refused"))
    response = client.get("/api/v1/models")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "OLLAMA_UNAVAILABLE"


def test_config_endpoint(client):
    response = client.get("/api/v1/config")
    assert response.status_code == 200
    body = response.json()
    assert body["allowed_languages"] == ["en", "pt"]
    assert body["max_context_questions"] == 5


# ---------------------------------------------------------------- WebSocket


def _send_audio_chunk(audio_ws) -> None:
    """Send enough frames to fill one ~2s Whisper chunk (frame <= 4096 bytes)."""
    for _ in range(20):
        audio_ws.send_bytes(b"\x00\x00" * 2000)


def test_audio_ws_flow_emits_events_in_order(client, mock_ollama_models, mock_ollama_chat, mock_google_translate):
    session_id = _create_session(client, mock_ollama_models)

    with client.websocket_connect(f"/api/v1/sessions/{session_id}/events") as events_ws:
        with client.websocket_connect(f"/api/v1/sessions/{session_id}/audio") as audio_ws:
            first = audio_ws.receive_json()
            assert first["event"] == "audio_ws_connected"

            # Interviewer speaks: a transcript segment arrives, no question yet.
            _send_audio_chunk(audio_ws)
            transcript = events_ws.receive_json()
            assert transcript["event"] == "transcript_segment"
            assert transcript["speaker"] == "interviewer"

            # The toggle triggers generation for the last interviewer segment.
            response = client.post(f"/api/v1/sessions/{session_id}/speaker", json={"speaker": "user"})
            assert response.status_code == 200

            received = []
            # All-mode translation (default) emits a segment_translated per
            # segment before the question/suggestion events.
            for _ in range(10):
                event = events_ws.receive_json()
                received.append(event["event"])
                if "suggestion_ready" in received:
                    break

        assert "question_detected" in received
        assert "suggestion_ready" in received

    # Closing the audio WS stops the session automatically.
    response = client.get(f"/api/v1/sessions/{session_id}")
    assert response.status_code == 200
    assert response.json()["status"] == SESSION_STATUS_ENDED


def test_audio_ws_close_in_latest_mode_translates_last_bubble(client, mock_ollama_models, mock_google_translate):
    """Closing the audio connection finalizes and drains the last bubble in
    ``latest`` mode before the session auto-stops, so its translation is
    emitted and persisted (and the Markdown export can render it)."""
    session_id = _create_session(client, mock_ollama_models)
    response = client.post(f"/api/v1/sessions/{session_id}/translation-mode", json={"mode": "latest"})
    assert response.status_code == 200

    with (
        client.websocket_connect(f"/api/v1/sessions/{session_id}/events") as events_ws,
        client.websocket_connect(f"/api/v1/sessions/{session_id}/audio") as audio_ws,
    ):
        audio_ws.receive_json()  # audio_ws_connected
        _send_audio_chunk(audio_ws)
        transcript = events_ws.receive_json()
        assert transcript["event"] == "transcript_segment"

        # Send the disconnect manually. The TestClient runs the websocket app
        # in a separate thread, so the server's drain (finalize turn + wait for
        # the translation worker) finishes here, before the context exit
        # cancels the app coroutine. Poll the status instead of sleeping a
        # fixed amount so the test stays deterministic.
        audio_ws.close()
        session_service = client.app.state.context.session_service
        # The server's own drain is capped at TURN_DRAIN_TIMEOUT_SECONDS (10s),
        # so poll with margin to stay deterministic on slow machines.
        deadline = time.monotonic() + 30
        while True:
            session = session_service.get_session(session_id)
            if session.status == SESSION_STATUS_ENDED:
                break
            if time.monotonic() >= deadline:
                break
            time.sleep(0.05)

    assert session.status == SESSION_STATUS_ENDED
    assert session.segments
    assert session.segments[-1].translated_text is not None


def test_audio_ws_close_stops_session(client, mock_ollama_models, mock_ollama_chat):
    session_id = _create_session(client, mock_ollama_models)
    with client.websocket_connect(f"/api/v1/sessions/{session_id}/audio") as audio_ws:
        assert audio_ws.receive_json()["event"] == "audio_ws_connected"
        audio_ws.send_bytes(b"\x00\x00" * 100)

    # Auto-stop after close.
    status = client.get(f"/api/v1/sessions/{session_id}").json()
    assert status["status"] == SESSION_STATUS_ENDED


def test_second_audio_connection_returns_ws_already_connected(
    client, mock_ollama_models, mock_ollama_chat
):
    session_id = _create_session(client, mock_ollama_models)
    with client.websocket_connect(f"/api/v1/sessions/{session_id}/audio") as first:
        assert first.receive_json()["event"] == "audio_ws_connected"
        with client.websocket_connect(f"/api/v1/sessions/{session_id}/audio") as second:
            event = second.receive_json()
            assert event["event"] == "error"
            assert event["code"] == "WS_ALREADY_CONNECTED"


def test_events_ws_receives_question_and_suggestion(client, mock_ollama_models, mock_ollama_chat, mock_google_translate):
    session_id = _create_session(client, mock_ollama_models)
    with client.websocket_connect(f"/api/v1/sessions/{session_id}/events") as events_ws:
        with client.websocket_connect(f"/api/v1/sessions/{session_id}/audio") as audio_ws:
            audio_ws.receive_json()  # audio_ws_connected
            _send_audio_chunk(audio_ws)
            transcript = events_ws.receive_json()
            assert transcript["event"] == "transcript_segment"

            response = client.post(f"/api/v1/sessions/{session_id}/speaker", json={"speaker": "user"})
            assert response.status_code == 200

            events = {}
            # All-mode translation (default) emits a segment_translated per
            # segment alongside the question/suggestion events. Keep reading
            # until both the translation and the suggestion have arrived.
            for _ in range(10):
                event = events_ws.receive_json()
                events[event["event"]] = event
                if "suggestion_ready" in events and "segment_translated" in events:
                    break

            # The question is the LAST interviewer segment.
            assert "segment_translated" in events
            assert events["question_detected"]["text"] == "I have five years of experience."
            assert events["suggestion_ready"]["translated_text"].startswith("Cuéntame")
            assert events["suggestion_ready"]["answer"].startswith("I have five years of experience")
            assert events["suggestion_ready"]["translated_answer"].startswith("Tengo cinco años")

        # After the audio socket closes, the session stops and session_ended fires.
        ended = events_ws.receive_json()
        assert ended["event"] == "session_ended"
        assert ended["session_id"] == session_id


def test_speaker_user_without_interviewer_segment_returns_409(client, mock_ollama_models):
    session_id = _create_session(client, mock_ollama_models)
    response = client.post(f"/api/v1/sessions/{session_id}/speaker", json={"speaker": "user"})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "NO_INTERVIEWER_SEGMENT"


def test_speaker_validation_and_ended_session(client, mock_ollama_models):
    session_id = _create_session(client, mock_ollama_models)
    response = client.post(f"/api/v1/sessions/{session_id}/speaker", json={"speaker": "moderator"})
    assert response.status_code == 422
    assert "speaker" in response.json()["error"]["details"]

    client.post(f"/api/v1/sessions/{session_id}/stop")
    response = client.post(f"/api/v1/sessions/{session_id}/speaker", json={"speaker": "user"})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SESSION_NOT_ACTIVE"


def test_translation_mode_endpoint(client, mock_ollama_models):
    session_id = _create_session(client, mock_ollama_models)
    response = client.post(f"/api/v1/sessions/{session_id}/translation-mode", json={"mode": "all"})
    assert response.status_code == 200
    assert response.json()["status"] == SESSION_STATUS_ACTIVE

    response = client.post(f"/api/v1/sessions/{session_id}/translation-mode", json={"mode": "streaming"})
    assert response.status_code == 422
    assert "mode" in response.json()["error"]["details"]

    client.post(f"/api/v1/sessions/{session_id}/stop")
    response = client.post(f"/api/v1/sessions/{session_id}/translation-mode", json={"mode": "all"})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SESSION_NOT_ACTIVE"


def test_transcription_error_keeps_session_active(client_flaky, mock_ollama_models):
    """A Whisper failure emits PROCESSING_ERROR instead of closing the session."""
    session_id = _create_session(client_flaky, mock_ollama_models)
    with (
        client_flaky.websocket_connect(f"/api/v1/sessions/{session_id}/events") as events_ws,
        client_flaky.websocket_connect(f"/api/v1/sessions/{session_id}/audio") as audio_ws,
    ):
        audio_ws.receive_json()  # audio_ws_connected
        # First chunk (16 frames x 4000 bytes = 64000) -> TranscriptionError.
        # The error is also forwarded on the audio channel (direct send).
        for _ in range(16):
            audio_ws.send_bytes(b"\x00\x00" * 2000)
        error_event = audio_ws.receive_json()
        assert error_event["event"] == "error"
        assert error_event["code"] == "PROCESSING_ERROR"

        # A later chunk still transcribes, so the session kept running.
        for _ in range(16):
            audio_ws.send_bytes(b"\x00\x00" * 2000)
        transcript = None
        for _ in range(4):
            event = events_ws.receive_json()
            if event["event"] == "transcript_segment":
                transcript = event
                break
        assert transcript is not None
        assert transcript["text"] == "Recovered segment."

        # Session is still active while the audio connection stays open.
        status = client_flaky.get(f"/api/v1/sessions/{session_id}")
        assert status.status_code == 200
        assert status.json()["status"] == SESSION_STATUS_ACTIVE


def test_audio_ws_for_ended_session_rejected(client, mock_ollama_models):
    session_id = _create_session(client, mock_ollama_models)
    client.post(f"/api/v1/sessions/{session_id}/stop")
    with client.websocket_connect(f"/api/v1/sessions/{session_id}/audio") as ws:
        event = ws.receive_json()
        assert event["event"] == "error"
        assert event["code"] == "SESSION_NOT_ACTIVE"


def test_events_ws_unknown_session_closed(client):
    with pytest.raises(WebSocketDisconnect), client.websocket_connect(
        "/api/v1/sessions/00000000-0000-0000-0000-000000000000/events"
    ):
        pass
