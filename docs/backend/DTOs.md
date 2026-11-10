# DTOs
> Data transfer object definitions for the SpeakAssist backend.

## Purpose

- Defines every request and response payload.
- Defines every WebSocket event payload.
- Defines the serialization format.

## Scope

Includes:

- REST request bodies.
- REST response bodies.
- WebSocket event payloads.

Excludes:

- Validation rules. See `VALIDATIONS.md`.
- Error envelopes. See `ERROR_HANDLING.md`.

## Definitions

- `DTO` = Data transfer object, a JSON-serializable payload.
- `ISO-8601` = UTC timestamp with `Z` suffix.
- `UUID` = Hexadecimal string with dashes.

## Serialization

- All REST bodies are JSON with UTF-8 encoding.
- All event payloads are JSON with UTF-8 encoding.
- Timestamps follow ISO-8601.
- `null` represents an absent optional value.

## SessionCreateRequest

Used by `POST /api/v1/sessions`.

```json
{
  "pre_session_context": "Backend Node.js interview. I have 3 years of experience with NestJS and PostgreSQL.",
  "language": "en",
  "answer_level": "b1",
  "model": "qwen2.5:7b"
}
```

Fields:

| Field | Type | Required |
|-------|------|----------|
| `pre_session_context` | string | no (empty string allowed) |
| `language` | string or null | no |
| `answer_level` | string or null | no |
| `model` | string | yes |

- An empty `pre_session_context` is allowed; the assistant prompt omits the `INTERVIEW CONTEXT:` block in that case.
- `answer_level` is a CEFR level (`a1`, `a2`, `b1`, `b2`, `c1`, `c2`) or `null`. When set, the assistant prompt writes the suggested answer using vocabulary and grammar appropriate for that level.

## SpeakerRequest

Used by `POST /api/v1/sessions/{session_id}/speaker`.

```json
{
  "speaker": "user"
}
```

Fields:

| Field | Type | Required |
|-------|------|----------|
| `speaker` | `"interviewer"` or `"user"` | yes |

Switching to `user` marks the last `interviewer` segment as the current question and starts answer generation.

## TranslationModeRequest

Used by `POST /api/v1/sessions/{session_id}/translation-mode`.

```json
{
  "mode": "all"
}
```

Fields:

| Field | Type | Required |
|-------|------|----------|
| `mode` | `"latest"` or `"all"` | yes |

- `latest`: only the most recent conversation bubble is translated, and only once the turn ends (speaker toggle, silence, or a pause gap); stale turn translations are discarded.
- `all` (default): every bubble is translated as it accumulates; each new segment re-translates the whole bubble text (latest-wins), so the translation covers the whole result, not just the last fragment.

## SessionStatusResponse

Used by session lifecycle endpoints.

```json
{
  "session_id": "9a1f2c38-7f0e-4c1d-9b3e-2a1c4d5e6f7a",
  "status": "active",
  "start_time": "2026-08-10T18:30:00Z",
  "end_time": null,
  "language": "en",
  "model": "qwen2.5:7b",
  "question_count": 0,
  "segment_count": 0
}
```

Fields:

| Field | Type | Meaning |
|-------|------|---------|
| `session_id` | UUID | Session identifier |
| `status` | "active" or "ended" | Session state |
| `start_time` | ISO-8601 | Session start |
| `end_time` | ISO-8601 or null | Session stop, null while active |
| `language` | string | Interview language or empty string |
| `model` | string | Selected Ollama model |
| `question_count` | integer | Detected questions |
| `segment_count` | integer | Transcript segments |

## ExportResponse

Used by `POST /api/v1/sessions/{session_id}/export`.

```json
{
  "export_path": "/home/user/.local/share/speakassist/exports/interview-20260810-183200.md",
  "file_name": "interview-20260810-183200.md"
}
```

Fields:

| Field | Type | Meaning |
|-------|------|---------|
| `export_path` | string | Absolute path on the host |
| `file_name` | string | File name only |

## ModelInfo

Item in `GET /api/v1/models`.

```json
{
  "name": "qwen2.5:7b",
  "size_bytes": 4683679132,
  "family": "qwen2",
  "modified_at": "2026-07-01T10:00:00Z"
}
```

Fields:

| Field | Type | Meaning |
|-------|------|---------|
| `name` | string | Ollama model name |
| `size_bytes` | integer | Model size in bytes |
| `family` | string | Model family |
| `modified_at` | ISO-8601 | Last modification |

## ConfigResponse

Used by `GET /api/v1/config`.

```json
{
  "allowed_languages": ["en", "pt"],
  "max_context_questions": 5
}
```

Fields:

| Field | Type | Meaning |
|-------|------|---------|
| `allowed_languages` | string array | Interview languages selectable at session start |
| `max_context_questions` | integer | Conversation bubble history window size |

## WebSocket Events

All events are JSON objects with a `event` string field.

### audio_ws_connected

Sent on the audio channel when the Audio Capturer connects.

```json
{
  "event": "audio_ws_connected",
  "session_id": "9a1f2c38-7f0e-4c1d-9b3e-2a1c4d5e6f7a"
}
```

### transcript_segment

Emitted when Whisper transcribes a segment.

```json
{
  "event": "transcript_segment",
  "session_id": "9a1f2c38-7f0e-4c1d-9b3e-2a1c4d5e6f7a",
  "segment_id": "1",
  "text": "Tell me about your experience with Node.js.",
  "language": "en",
  "start_time": 12.4,
  "end_time": 15.1
}
```

Fields:

| Field | Type | Meaning |
|-------|------|---------|
| `segment_id` | string | Monotonic segment number |
| `text` | string | Transcribed text |
| `language` | string | Detected language code |
| `start_time` | number | Whisper start offset in seconds |
| `end_time` | number | Whisper end offset in seconds |

### transcript_segment

Emitted when Whisper transcribes a segment.

```json
{
  "event": "transcript_segment",
  "session_id": "9a1f2c38-7f0e-4c1d-9b3e-2a1c4d5e6f7a",
  "segment_id": "1",
  "text": "Tell me about your experience with Node.js.",
  "language": "en",
  "speaker": "interviewer",
  "start_time": 12.4,
  "end_time": 15.1
}
```

Fields:

| Field | Type | Meaning |
|-------|------|---------|
| `segment_id` | string | Monotonic segment number |
| `text` | string | Transcribed text |
| `language` | string | Detected language code |
| `speaker` | `"interviewer"` or `"user"` | Speaker role at the moment of transcription |
| `start_time` | number | Whisper start offset in seconds |
| `end_time` | number | Whisper end offset in seconds |

### segment_translated

Emitted when a whole conversation bubble (speaker turn) is translated to Spanish. The event is keyed on the LAST segment id of the bubble; the overlay displays it as the bubble translation. The same translation is persisted on that last segment of the session (`TranscriptSegment.translated_text`), which is what the Markdown export renders in the chat log.

```json
{
  "event": "segment_translated",
  "session_id": "9a1f2c38-7f0e-4c1d-9b3e-2a1c4d5e6f7a",
  "segment_id": "3",
  "translated_text": "Cuéntame sobre tu experiencia con Node.js."
}
```

Fields:

| Field | Type | Meaning |
|-------|------|---------|
| `segment_id` | string | The last segment id of the translated bubble |
| `translated_text` | string | Spanish translation of the whole bubble text |

### question_detected

Emitted when a question is detected.

```json
{
  "event": "question_detected",
  "session_id": "9a1f2c38-7f0e-4c1d-9b3e-2a1c4d5e6f7a",
  "question_id": "1",
  "text": "Tell me about your experience with Node.js.",
  "language": "en"
}
```

### suggestion_ready

Emitted when the Suggested Answer is ready. The answer is a SINGLE context-aware response (not key points): technical questions are answered technically using the conversation; personal questions use the interview context.

```json
{
  "event": "suggestion_ready",
  "session_id": "9a1f2c38-7f0e-4c1d-9b3e-2a1c4d5e6f7a",
  "question_id": "1",
  "translated_text": "Cuéntame sobre tu experiencia con Node.js.",
  "answer": "I have 5 years of experience building REST APIs with NestJS and PostgreSQL, using modules, dependency injection, and middleware.",
  "translated_answer": "Tengo 5 años de experiencia construyendo APIs REST con NestJS y PostgreSQL, usando módulos, inyección de dependencias y middleware."
}
```

### suggestion_failed

Emitted when the generation fails.

```json
{
  "event": "suggestion_failed",
  "session_id": "9a1f2c38-7f0e-4c1d-9b3e-2a1c4d5e6f7a",
  "question_id": "1",
  "error_code": "OLLAMA_UNAVAILABLE",
  "message": "Ollama is not reachable."
}
```

### session_ended

Emitted when the session stops.

```json
{
  "event": "session_ended",
  "session_id": "9a1f2c38-7f0e-4c1d-9b3e-2a1c4d5e6f7a"
}
```

### error

Emitted for unsolicited failures.

```json
{
  "event": "error",
  "session_id": null,
  "code": "OLLAMA_TIMEOUT",
  "message": "The generation request timed out."
}
```

## Related Documents

- `ENDPOINTS.md`
- `VALIDATIONS.md`
- `ERROR_HANDLING.md`
- `MODULES.md`