# Security
> Security posture for the SpeakAssist backend.

## Purpose

- Defines the security model of the local backend.

## Scope

Includes:

- Network binding.
- CORS.
- Input sanitization.
- Secret management.
- Data handling limits.

Excludes:

- Authentication and authorization. The backend has none by design.

## Definitions

- `Trusted origin` = The overlay origin served from the local machine.

## Model

- The backend is a single-user local tool.
- No authentication or authorization is required.
- The backend binds to `127.0.0.1` only.
- The backend MUST NOT be reachable from other network interfaces.

## CORS

- Allowed origins: `http://localhost:*`, `http://127.0.0.1:*`, and `tauri://localhost`.
- The `tauri://localhost` origin is the Tauri webview custom protocol in production.
- Allowed methods: `GET`, `POST`.
- Allowed headers: `Content-Type`.
- Credentials: disabled.
- Websocket channels do not use CORS.

## Network Exposure

- Port `8000` on `127.0.0.1`.
- Host networking is used only to reach Ollama at `127.0.0.1:11434`.
- The Ollama port MUST NOT be exposed from the container to external interfaces.

## Input Sanitization

- Model names MUST match the pattern `[A-Za-z0-9_:./-]+`.
- Pre-session context MUST be truncated to 10000 characters.
- Prompt content MUST be inserted as plain text, never as a system command.
- Session ids MUST be valid UUIDs.

## Secret Management

- The backend requires no secrets.
- No API keys or tokens are stored in the container.

## Data Handling

- Audio leaves the host only as a local WebSocket stream to the container.
- No audio is sent to external services.
- Logs MUST NOT contain raw prompts, raw audio, or private context beyond a 200-character truncated prefix. See `LOGGING.md`.

## Abuse Protection

- One active session at a time limits resource use.
- Audio frames over 4096 bytes close the connection.
- The context window is bounded by `MAX_CONTEXT_QUESTIONS`.
- The above limits prevent unbounded memory growth.

## Related Documents

- `BACKEND.md`
- `LOGGING.md`
- `DEPLOYMENT.md`