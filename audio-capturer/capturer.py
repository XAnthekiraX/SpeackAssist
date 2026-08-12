#!/usr/bin/env python3
"""SpeakAssist Audio Capturer (componente nativo del host).

Captura el monitor de audio del sistema (PipeWire/PulseAudio), lo re-muestrea a
PCM 16-bit little-endian, mono, 16 kHz y lo transmite por WebSocket al backend
en frames binarios de como máximo 4096 bytes.

Contrato: docs/backend/INTEGRATIONS.md -> "Audio Capturer".
Endpoint:  WS /api/v1/sessions/{session_id}/audio

Solo utiliza la biblioteca estándar de Python (>= 3.8). Requiere `parec`
(PulseAudio) o `pw-record` (PipeWire) instalados en el host.

Uso:
    python3 capturer.py --session <session_id>

Variables de entorno:
    SPEAKASSIST_BACKEND_URL   URL base del backend (por defecto http://127.0.0.1:8000)
    SPEAKASSIST_AUDIO_DEVICE  Fuente/monitor PulseAudio (por defecto @DEFAULT_MONITOR@)
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import os
import select
import shutil
import signal
import socket
import ssl
import struct
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlparse

FRAME_BYTES = 4096
WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_HANDSHAKE_BYTES = 65536
SAMPLE_RATE = 16000
CHANNELS = 1


LOG_FILE = os.path.join(tempfile.gettempdir(), "speakassist-audio-capturer.log")


def log(message: str) -> None:
    """Registra en stderr y en un archivo para diagnóstico (por qué salió)."""
    line = f"[audio-capturer] {message}"
    print(line, file=sys.stderr, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


class WebSocketError(Exception):
    """Error de protocolo o de conexión WebSocket."""


class WebSocketClient:
    """Cliente WebSocket minimalista (RFC 6455), solo stdlib."""

    def __init__(self, host: str, port: int, path: str, tls: bool) -> None:
        self._host = host
        self._port = port
        raw_socket = socket.create_connection((host, port), timeout=10)
        if tls:
            raw_socket = ssl.create_default_context().wrap_socket(raw_socket, server_hostname=host)
        self._sock = raw_socket
        # La espera principal la gestiona select(); el timeout evita que un
        # servidor colgado bloquee el cierre por señal.
        self._sock.settimeout(10)
        self._buffer = bytearray()
        self._handshake(path)

    def fileno(self) -> int:
        return self._sock.fileno()

    def close(self) -> None:
        try:
            self._sock.close()
        except OSError:
            pass

    def _read_exact(self, size: int) -> bytes:
        while len(self._buffer) < size:
            try:
                chunk = self._sock.recv(4096)
            except socket.timeout as exc:
                raise WebSocketError("Read timeout waiting for data") from exc
            if not chunk:
                raise WebSocketError("Connection closed while reading a frame")
            self._buffer.extend(chunk)
        data = bytes(self._buffer[:size])
        del self._buffer[:size]
        return data

    def _read_until(self, marker: bytes) -> bytes:
        while marker not in self._buffer:
            if len(self._buffer) > MAX_HANDSHAKE_BYTES:
                raise WebSocketError("Handshake response too large")
            try:
                chunk = self._sock.recv(4096)
            except socket.timeout as exc:
                raise WebSocketError("Read timeout during the handshake") from exc
            if not chunk:
                raise WebSocketError("Connection closed during the handshake")
            self._buffer.extend(chunk)
        index = self._buffer.index(marker) + len(marker)
        data = bytes(self._buffer[:index])
        del self._buffer[:index]
        return data

    def _handshake(self, path: str) -> None:
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        request = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {self._host}:{self._port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n"
            "\r\n"
        )
        self._sock.sendall(request.encode("ascii"))
        raw = self._read_until(b"\r\n\r\n")
        lines = raw.split(b"\r\n")
        if b" 101 " not in lines[0]:
            raise WebSocketError(f"Handshake rejected: {lines[0].decode('ascii', 'replace')}")
        headers = {}
        for line in lines[1:]:
            name, sep, value = line.partition(b":")
            if sep:
                headers[name.decode("ascii").lower().strip()] = value.decode("ascii").strip()
        expected = base64.b64encode(
            hashlib.sha1((key + WS_GUID).encode("ascii")).digest()
        ).decode("ascii")
        if headers.get("sec-websocket-accept") != expected:
            raise WebSocketError("Invalid Sec-WebSocket-Accept header")

    def send_frame(self, opcode: int, payload: bytes) -> None:
        header = bytearray([0x80 | opcode])
        length = len(payload)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header += struct.pack(">H", length)
        else:
            header.append(0x80 | 127)
            header += struct.pack(">Q", length)
        mask = os.urandom(4)
        header += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self._sock.sendall(bytes(header) + masked)

    def send_binary(self, payload: bytes) -> None:
        self.send_frame(0x2, payload)

    def send_pong(self, payload: bytes) -> None:
        self.send_frame(0xA, payload)

    def send_close(self) -> None:
        try:
            self.send_frame(0x8, b"")
        except OSError:
            pass

    def recv_frame(self) -> tuple[int, bytes]:
        """Lee UNA trama completa y devuelve (opcode, payload).

        Un ping se responde con pong y se devuelve (opcode 0x9); el bucle
        principal vuelve a select() en lugar de bloquear esperando la
        siguiente trama. Bloquear aquí tras un ping mataría la captura por
        el socket timeout (~10 s) y cerraría la sesión a los ~20-30 s
        (uvicorn envía pings cada 20 s por defecto).
        """
        b1, b2 = self._read_exact(2)
        opcode = b1 & 0x0F
        masked = bool(b2 & 0x80)
        length = b2 & 0x7F
        if length == 126:
            length = struct.unpack(">H", self._read_exact(2))[0]
        elif length == 127:
            length = struct.unpack(">Q", self._read_exact(8))[0]
        mask = self._read_exact(4) if masked else b""
        payload = self._read_exact(length)
        if masked:
            payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        if opcode == 0x9:  # ping -> pong
            self.send_pong(payload)
        return opcode, payload


def parse_base_url(url: str) -> tuple[str, int, str, bool]:
    """Devuelve (host, port, path, tls) a partir de una URL http(s)/ws(s)."""
    parsed = urlparse(url)
    scheme = (parsed.scheme or "http").lower()
    tls = scheme in ("wss", "https")
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or (443 if tls else 80)
    path = parsed.path.rstrip("/")
    return host, port, path, tls


def resolve_monitor_name() -> str | None:
    """Devuelve el nombre de la primera fuente PulseAudio tipo monitor ('.monitor')."""
    try:
        output = subprocess.run(
            ["pactl", "list", "short", "sources"],
            capture_output=True,
            text=True,
            timeout=5,
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    for line in output.splitlines():
        parts = line.split()
        if len(parts) >= 2 and ".monitor" in parts[1]:
            return parts[1]
    return None


def recorder_command(device: str) -> list[str] | None:
    """Construye el comando que emite PCM 16-bit LE mono 16 kHz por stdout."""
    if shutil.which("parec"):
        return [
            "parec",
            "--device", device,
            "--format", "s16le",
            "--rate", str(SAMPLE_RATE),
            "--channels", str(CHANNELS),
            "--raw",
        ]
    if shutil.which("pw-record"):
        command = [
            "pw-record",
            "--format", "s16",
            "--rate", str(SAMPLE_RATE),
            "--channels", str(CHANNELS),
            "--raw",
        ]
        target = device
        if target.startswith("@"):
            target = resolve_monitor_name() or ""
        if target:
            command += ["--target", target]
        return command
    return None


def connect_with_retries(
    host: str, port: int, path: str, tls: bool, retries: int
) -> WebSocketClient:
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            return WebSocketClient(host, port, path, tls)
        except (OSError, WebSocketError) as exc:
            last_error = exc
            if attempt < retries:
                log(f"Intento {attempt}/{retries} fallido ({exc}); reintentando en 1 s...")
                time.sleep(1)
    raise WebSocketError(str(last_error or "connection failed"))


def main() -> int:
    parser = argparse.ArgumentParser(description="SpeakAssist system audio capturer")
    parser.add_argument("--session", required=True, help="Id de la sesión activa")
    parser.add_argument(
        "--url",
        default=os.environ.get("SPEAKASSIST_BACKEND_URL", "http://127.0.0.1:8000"),
        help="URL base del backend (por defecto http://127.0.0.1:8000)",
    )
    parser.add_argument(
        "--device",
        default=os.environ.get("SPEAKASSIST_AUDIO_DEVICE", "@DEFAULT_MONITOR@"),
        help="Fuente/monitor PulseAudio (por defecto @DEFAULT_MONITOR@)",
    )
    parser.add_argument("--retries", type=int, default=3)
    args = parser.parse_args()

    command = recorder_command(args.device)
    if command is None:
        log("ERROR: ni 'parec' ni 'pw-record' están disponibles. Instala pulseaudio-utils o pipewire-tools.")
        return 1

    host, port, base_path, tls = parse_base_url(args.url)
    path = f"{base_path}/api/v1/sessions/{args.session}/audio"

    log(f"Capturando monitor '{args.device}' con: {' '.join(command)}")
    proc = subprocess.Popen(command, stdout=subprocess.PIPE)

    stop_flag = [False]

    def on_signal(_signum: int, _frame: object) -> None:
        stop_flag[0] = True

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    try:
        websocket = connect_with_retries(host, port, path, tls, args.retries)
    except WebSocketError as exc:
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
        log(f"ERROR: no se pudo conectar con el backend: {exc}")
        return 1

    try:
        opcode, payload = websocket.recv_frame()
        if opcode == 0x8:
            log("El servidor cerró la conexión antes de comenzar.")
            return 0
        log(f"Conectado: {payload.decode('utf-8', 'replace')[:80]}")

        recv_fd = proc.stdout.fileno()
        sock_fd = websocket.fileno()
        while not stop_flag[0]:
            readable, _, _ = select.select([recv_fd, sock_fd], [], [], 0.5)
            for fd in readable:
                if fd == sock_fd:
                    try:
                        frame_opcode, _ = websocket.recv_frame()
                    except socket.timeout:
                        # Trama incompleta o wakeup espurio: volver a select().
                        continue
                    except (WebSocketError, OSError):
                        return 0
                    if frame_opcode == 0x8:  # close: el backend detuvo la sesión
                        log("El backend cerró la conexión; captura finalizada.")
                        return 0
                else:
                    data = os.read(recv_fd, FRAME_BYTES)
                    if not data:
                        log("El capturador de audio terminó (EOF).")
                        return 0
                    try:
                        websocket.send_binary(data)
                    except socket.timeout:
                        # Backpressure: el backend está temporalmente sin leer.
                        # Descartar la trama y seguir evita que la sesión se
                        # cierre sola por un timeout de envío.
                        log("Backpressure: timeout al enviar; trama descartada.")
                    except (WebSocketError, OSError):
                        log("Conexión con el backend perdida durante el envío.")
                        return 0
        log("Detenido por señal.")
        return 0
    except WebSocketError as exc:
        log(f"ERROR durante la transmisión: {exc}")
        return 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
        websocket.send_close()
        websocket.close()


if __name__ == "__main__":
    sys.exit(main())
