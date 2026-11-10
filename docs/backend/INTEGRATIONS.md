# Integrations
> External service contracts for the SpeakAssist backend.

## Purpose

- Defines the Ollama contract.
- Defines the Google Translate contract.
- Defines the Whisper contract.
- Defines the Audio Capturer contract (now integrated within the unified application).

## Scope

Includes:

- Ollama HTTP calls.
- Google Translate HTTP calls.
- faster-whisper usage.
- Audio Capturer network contract (now part of the unified application).

Excludes:

- Overlay frontend internals.

## Scope

Includes:

- Ollama HTTP calls.
- Google Translate HTTP calls.
- faster-whisper usage.
- Audio Capturer network contract.

Excludes:

- Overlay frontend internals.

## Definitions

- `Ollama` = The local LLM HTTP service running on the host.
- `Google Translate` = The free web translation endpoint used for real-time bubble translation.
- `Audio Capturer` = The host component streaming system audio.
- `Frame` = A binary WebSocket audio message.

## Ollama

Base URL:

- `OLLAMA_BASE_URL` environment variable.
- Default: `http://127.0.0.1:11434`.

The backend MUST reach Ollama over the local loopback interface. Ollama runs as a local host service.

### GET /api/tags

Lists installed models.

- Maps to `GET /api/v1/models`.
- Timeout: 10 seconds.
- Failure emits `OLLAMA_UNAVAILABLE`.

### POST /api/chat

Generates the Suggested Answer.

Request:

```json
{
  "model": "qwen2.5:7b",
  "stream": false,
  "messages": [
    { "role": "user", "content": "<prompt from BUSINESS_RULES.md>" }
  ],
  "options": {
    "temperature": 0.3,
    "num_predict": 500
  },
  "keep_alive": "5m"
}
```

Rules:

- Timeout: 60 seconds.
- Retries: 2 attempts with exponential backoff (1 second, 2 seconds).
- Retries apply only to transport failures and HTTP 5xx responses.
- HTTP 404 for an unknown model returns `MODEL_NOT_FOUND`.
- Connection refusal returns `OLLAMA_UNAVAILABLE`.
- Timeout returns `OLLAMA_TIMEOUT`.
- `num_predict` defaults to 500 for suggestion generation.

## Google Translate

Real-time bubble translation uses the public (unofficial) Google Translate web
endpoint, the same one consumed by `translate-shell` (`trans`). It is a fast,
non-LLM engine: ~100–500 ms per bubble versus seconds for the local LLM.

- Base URL: `https://translate.googleapis.com`.
- Endpoint: `GET /translate_a/single`.
- Query params: `client=gtx`, `sl=<source|auto>`, `tl=es`, `dt=t`, `q=<text>`.
- `sl` uses the Whisper-detected language when known; `auto` otherwise.
- `tl` is always `es` (the translation target is Spanish).
- Response: a JSON array whose first element lists `[translated, original, ...]`
  fragments; the client joins the translated fragments.
- Timeout: 10 seconds.
- Retries: 1 attempt with a 0.2s delay, only for transport failures and HTTP 5xx; 4xx (including rate limits) is not retried.
- The client sends a browser `User-Agent` header.
- A translation failure raises the underlying `httpx` exception; the
  `TranslationService` logs it at `warning` and emits no event, so the session
  keeps running.
- Requires outbound internet access from the host.

## Whisper (faster-whisper)

- Engine: `faster-whisper`.
- Model: `small`.
- Quantization: int8.
- Device: CPU.
- Compute type: `int8`.
- The model cache lives in a user cache directory so the model downloads on first run only.
- Language: derived from the session override. When `null`, Whisper auto-detects from the first segment.
- Chunks are decoded in order. Per-segment output includes `text`, `start`, and `end`.
- Near-silent chunks (RMS below `SILENCE_RMS_THRESHOLD`, ~-64 dBFS) are discarded before the model is invoked, so monitor silence never produces hallucinated segments (e.g. repeated "you") and never locks the interview language.
- A transcription failure returns `TRANSCRIPTION_ERROR`.

## Audio Capturer

Role:

- Captures system audio monitor.
- Connects to `WS /api/v1/sessions/{session_id}/audio`.
- Resamples to PCM 16-bit little-endian, mono, 16 kHz.
- Sends continuous binary `Frame` messages while the session is active.
- A `Frame` MUST NOT exceed 4096 bytes.
- On session stop, the server closes the connection.

Contract summary:

| Concern | Value |
|---------|-------|
| Format | PCM 16-bit little-endian |
| Channels | mono |
| Sample rate | 16 kHz |
| Transport | WebSocket binary frames |
| Endpoint | `WS /api/v1/sessions/{session_id}/audio` |

Implementation (reference):

- Location: `audio-capturer/capturer.py` (repo root).
- Host requirements: `python3` and `parec` (package `pulseaudio-utils`) or `pw-record` (package `pipewire-tools`).
- Captures the monitor as raw PCM: `parec --device @DEFAULT_MONITOR@ --format s16le --rate 16000 --channels 1 --raw` (`pw-record --format s16 --rate 16000 --channels 1 --raw --target <monitor>` as fallback).
- WebSocket client: standard library only (RFC 6455), no Python dependencies.
- Integrated within the unified application.
- The application launches it with the Tauri command `start_audio_capture` and stops it with `stop_audio_capture` (frontend wrapper `src/api/audioCapture.ts`).
- Env vars: `SPEAKASSIST_BACKEND_URL` (default `http://127.0.0.1:8000`), `SPEAKASSIST_AUDIO_DEVICE` (default `@DEFAULT_MONITOR@`); the Tauri shell honors `SPEAKASSIST_PYTHON` for the interpreter.
- Exits when the server closes the connection (session stop) or on SIGTERM.

## Data Contract Dependency

- The project has no database.
- Session state is transient in memory.
- No `database-documentation-architect` documentation is required.

## Related Documents

- `ENDPOINTS.md`
- `BUSINESS_RULES.md`
- `BACKEND.md`