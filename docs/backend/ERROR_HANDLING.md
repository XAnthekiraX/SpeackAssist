# Error Handling
> Error envelope and mapping for the SpeakAssist backend.

## Purpose

- Defines the global error format.
- Defines error codes and HTTP status mapping.

## Scope

Includes:

- REST error responses.
- WebSocket error events.

Excludes:

- Validation field rules. See `VALIDATIONS.md`.

## Definitions

- `Error Code` = Stable machine-readable identifier.
- `Envelope` = The JSON object returned to the client.

## Global Envelope

Every REST error MUST use this shape:

```json
{
  "error": {
    "code": "SESSION_NOT_FOUND",
    "message": "The session does not exist.",
    "details": {}
  }
}
```

Rules:

- `code` is a stable identifier.
- `message` is a human-readable description.
- `details` is an object; it may be empty.
- A validator failure populates `details` with one entry per failed field.

## Error Code Table

| Code | HTTP | When |
|------|------|------|
| VALIDATION_ERROR | 422 | Payload failed validation |
| SESSION_ALREADY_ACTIVE | 409 | A session is already running |
| SESSION_NOT_ACTIVE | 409 | Stop called on an inactive session |
| SESSION_NOT_ENDED | 409 | Export called on an active session |
| NO_INTERVIEWER_SEGMENT | 409 | Toggling to `user` with no interviewer segment yet |
| SESSION_NOT_FOUND | 404 | Session id does not exist |
| MODEL_NOT_FOUND | 404 | Selected model not present in Ollama |
| OLLAMA_UNAVAILABLE | 503 | Ollama is not reachable |
| OLLAMA_TIMEOUT | 504 | Ollama request exceeded the timeout |
| EXPORT_ERROR | 500 | The Markdown file could not be written |
| TRANSCRIPTION_ERROR | 500 | Whisper failed to transcribe |
| INTERNAL_ERROR | 500 | Unexpected failure |
| WS_ALREADY_CONNECTED | 409 | A second audio connection was rejected |
| WS_FRAME_TOO_LARGE | 400 | Audio frame exceeded 4096 bytes |
| ANSWER_PARSE_ERROR | 500 | The model output could not be parsed |

## WebSocket Errors

- WebSocket errors emit an `error` event.
- The event payload contains `code` and `message`.
- Failures on the audio channel close the connection only for `WS_FRAME_TOO_LARGE` and `WS_ALREADY_CONNECTED`.
- Other `error` events keep the connection open.

## Domain vs Infrastructure Errors

- Domain errors are raised by application services. They map to codes in the table.
- Infrastructure errors arrive from `ollama_client` and `whisper_engine`.
- Infrastructure errors MUST be wrapped into a domain code before crossing the API boundary.
- No raw exception text MUST reach the client.

## Logging of Errors

- Every handled error MUST be logged at `warning`.
- Every unexpected error MUST be logged at `error` with a stack trace.

## Related Documents

- `LOGGING.md`
- `ENDPOINTS.md`
- `VALIDATIONS.md`