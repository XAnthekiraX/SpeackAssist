"""WebSocket channels.

Contract in docs/backend/ENDPOINTS.md:

- ``WS /api/v1/sessions/{session_id}/audio``: binary PCM frames from the
  Audio Capturer; server sends ``audio_ws_connected`` first; a second
  connection is rejected with ``WS_ALREADY_CONNECTED``; frames over 4096
  bytes close with ``WS_FRAME_TOO_LARGE``; closing the connection stops the
  session automatically.
- ``WS /api/v1/sessions/{session_id}/events``: the Overlay receives the
  broadcast event stream; the socket is closed by the server after
  ``session_ended``.
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from speakassist.api.routes.sessions import TURN_DRAIN_TIMEOUT_SECONDS
from speakassist.domain.errors import (
    WS_ALREADY_CONNECTED,
    WS_FRAME_TOO_LARGE,
    SessionNotFoundError,
)
from speakassist.domain.events import (
    EVENT_AUDIO_WS_CONNECTED,
    EVENT_ERROR,
    EVENT_SESSION_ENDED,
    AudioWsConnectedEvent,
    ErrorEvent,
    with_event_type,
)
from speakassist.domain.models import SESSION_STATUS_ACTIVE
from speakassist.logging.json_formatter import (
    EVENT_AUDIO_WS_CLOSED,
    EVENT_INTERNAL_ERROR,
)
from speakassist.logging.json_formatter import (
    EVENT_AUDIO_WS_CONNECTED as LOG_AUDIO_WS_CONNECTED,
)

logger = logging.getLogger("speakassist.api.websocket")

MAX_FRAME_BYTES = 4096


class AudioConnectionManager:
    """Tracks the single audio connection per session."""

    def __init__(self) -> None:
        self._connections: dict[str, WebSocket] = {}

    def try_connect(self, session_id: str, websocket: WebSocket) -> bool:
        """Register the connection; False when one already exists."""
        if session_id in self._connections:
            return False
        self._connections[session_id] = websocket
        return True

    def disconnect(self, session_id: str) -> None:
        self._connections.pop(session_id, None)

    async def close(self, session_id: str) -> None:
        """Close the audio connection for a session (used on stop)."""
        websocket = self._connections.pop(session_id, None)
        if websocket is not None:
            try:
                await websocket.close()
            except Exception:  # noqa: BLE001, S110 - socket may already be gone
                pass


class EventBroadcaster:
    """Fan-out of event payloads to a session's event connections.

    ``emit`` is synchronous (called from application services) and schedules
    the async sends on the running event loop.
    """

    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)
        self._tasks: set[asyncio.Task] = set()

    def add(self, session_id: str, websocket: WebSocket) -> None:
        self._connections[session_id].add(websocket)

    def remove(self, session_id: str, websocket: WebSocket) -> None:
        connections = self._connections.get(session_id)
        if connections is not None:
            connections.discard(websocket)
            if not connections:
                self._connections.pop(session_id, None)

    def emit(self, session_id: str, payload: dict[str, Any]) -> None:
        # On session_ended the server closes the event sockets after the event
        # has been delivered, so the close happens in the same task as the send.
        close_after = payload.get("event") == EVENT_SESSION_ENDED
        for websocket in list(self._connections.get(session_id, ())):
            task = asyncio.create_task(self._send(websocket, payload, close_after=close_after))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

    async def _send(self, websocket: WebSocket, payload: dict[str, Any], close_after: bool = False) -> None:
        try:
            await websocket.send_json(payload)
            if close_after:
                await websocket.close()
        except Exception:  # noqa: BLE001, S110 - the connection may be gone
            pass


router = APIRouter(tags=["websocket"])


@router.websocket("/sessions/{session_id}/audio")
async def audio_ws(websocket: WebSocket, session_id: str) -> None:
    ctx: Any = websocket.app.state.context
    try:
        session = ctx.session_service.get_session(session_id)
    except SessionNotFoundError:
        await websocket.close()
        return
    if session.status != SESSION_STATUS_ACTIVE:
        await websocket.accept()
        await websocket.send_json(
            with_event_type(EVENT_ERROR, ErrorEvent(session_id=session_id, code="SESSION_NOT_ACTIVE", message="The session is not active.").to_payload())
        )
        await websocket.close()
        return

    if not ctx.audio_connections.try_connect(session_id, websocket):
        await websocket.accept()
        await websocket.send_json(
            with_event_type(
                EVENT_ERROR,
                ErrorEvent(
                    session_id=session_id,
                    code=WS_ALREADY_CONNECTED,
                    message="An audio connection is already established for this session.",
                ).to_payload(),
            )
        )
        await websocket.close()
        return

    await websocket.accept()
    session.audio_ws_connected = True
    logger.debug(
        "Audio WS connected",
        extra={"event": LOG_AUDIO_WS_CONNECTED, "session_id": session_id},
    )
    await websocket.send_json(
        with_event_type(EVENT_AUDIO_WS_CONNECTED, AudioWsConnectedEvent(session_id=session_id).to_payload())
    )
    ctx.transcription_service.start_stream(session_id)

    async def _report_processing_error(_session_id: str, _exc: Exception) -> None:
        # A processing failure (e.g. Whisper TRANSCRIPTION_ERROR) must NOT
        # stop the session: report it and keep the audio channel open
        # (BUSINESS_RULES.md "On any generation failure, emit
        # suggestion_failed and continue.").
        error_payload = with_event_type(
            EVENT_ERROR,
            ErrorEvent(
                session_id=session_id,
                code="PROCESSING_ERROR",
                message="The audio frame could not be processed.",
            ).to_payload(),
        )
        ctx.event_broadcaster.emit(session_id, error_payload)
        try:
            await websocket.send_json(error_payload)
        except Exception:  # noqa: BLE001, S110 - the socket may already be gone
            pass

    ctx.transcription_service.set_error_handler(session_id, _report_processing_error)
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break
            data = message.get("bytes")
            if data is None or len(data) == 0:
                continue
            if len(data) > MAX_FRAME_BYTES:
                await websocket.send_json(
                    with_event_type(
                        EVENT_ERROR,
                        ErrorEvent(
                            session_id=session_id,
                            code=WS_FRAME_TOO_LARGE,
                            message=f"Audio frame exceeds {MAX_FRAME_BYTES} bytes.",
                        ).to_payload(),
                    )
                )
                await websocket.close()
                break
            try:
                ctx.transcription_service.process_frame(session_id, data)
            except Exception as exc:
                # process_frame never awaits Whisper; failures here are
                # defensive only. Report and keep the channel open.
                logger.exception(
                    "Audio frame processing failed",
                    extra={"event": EVENT_INTERNAL_ERROR, "session_id": session_id},
                )
                await _report_processing_error(session_id, exc)
    except WebSocketDisconnect:
        pass
    finally:
        ctx.audio_connections.disconnect(session_id)
        # The session is still active here: finalize the current turn and let
        # the translation worker drain, so in "latest" mode the last bubble is
        # translated and persisted even when the connection dies without the
        # stop route (BUSINESS_RULES.md).
        ctx.translation_service.on_turn_end(session_id)
        await ctx.translation_service.wait_idle(session_id, timeout_seconds=TURN_DRAIN_TIMEOUT_SECONDS)
        ctx.transcription_service.end_stream(session_id)
        session.audio_ws_connected = False
        logger.debug(
            "Audio WS closed",
            extra={"event": EVENT_AUDIO_WS_CLOSED, "session_id": session_id},
        )
        # Closing the audio connection stops the session automatically.
        try:
            current = ctx.session_service.get_session(session_id)
        except SessionNotFoundError:
            current = None
        if current is not None and current.status == SESSION_STATUS_ACTIVE:
            ctx.session_service.stop_session(session_id)


@router.websocket("/sessions/{session_id}/events")
async def events_ws(websocket: WebSocket, session_id: str) -> None:
    ctx: Any = websocket.app.state.context
    try:
        ctx.session_service.get_session(session_id)
    except SessionNotFoundError:
        await websocket.close()
        return
    await websocket.accept()
    ctx.event_broadcaster.add(session_id, websocket)
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break
    except WebSocketDisconnect:
        pass
    finally:
        ctx.event_broadcaster.remove(session_id, websocket)
