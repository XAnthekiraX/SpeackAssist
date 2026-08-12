# Validations
> Input validation rules for the SpeakAssist backend.

## Purpose

- Defines every validation rule.
- Defines the failure response format.

## Scope

Includes:

- Field validation rules for REST and WebSocket inputs.

Excludes:

- Business state rules. See `BUSINESS_RULES.md`.

## Definitions

- `validated` = The field passes all rules in this document.
- `trim` = Remove leading and trailing whitespace.

## Strategy

- All REST request bodies MUST be validated with Pydantic v2 schemas.
- Validation MUST run before any business logic.
- A validation failure MUST return `422` with `VALIDATION_ERROR`.

## Field Rules

### pre_session_context

| Rule | Value |
|------|-------|
| Type | string |
| Required | no |
| Trimming | applied |
| Min length after trim | 0 characters (empty allowed) |
| Max length after trim | 10000 characters |
| Empty after trim | allowed |

### language

| Rule | Value |
|------|-------|
| Type | string or null |
| Required | no |
| Allowed values | `en`, `pt` |
| Unknown value | rejected |
| Present as empty string | rejected |

### answer_level

| Rule | Value |
|------|-------|
| Type | string or null |
| Required | no |
| Trimming | applied (then lowercased) |
| Allowed values | `a1`, `a2`, `b1`, `b2`, `c1`, `c2` |
| Unknown value | rejected |
| Present as empty string | rejected |

### model

| Rule | Value |
|------|-------|
| Type | string |
| Required | yes |
| Trimming | applied |
| Min length after trim | 1 character |
| Max length after trim | 100 characters |
| Pattern | `[A-Za-z0-9_:./-]+` |
| Value absent from `GET /api/v1/models` | rejected with `MODEL_NOT_FOUND` |

### session_id

| Rule | Value |
|------|-------|
| Type | UUID |
| Required | yes |
| Invalid UUID | rejected |

### speaker

Body of `POST /api/v1/sessions/{session_id}/speaker`.

| Rule | Value |
|------|-------|
| Type | string |
| Required | yes |
| Allowed values | `interviewer`, `user` |
| Unknown value | rejected |

### translation_mode

Body of `POST /api/v1/sessions/{session_id}/translation-mode`.

| Rule | Value |
|------|-------|
| Type | string |
| Required | yes |
| Allowed values | `latest`, `all` |
| Unknown value | rejected |

## Cross-Field Rules

- `language` may be `null`. When `null`, the backend auto-detects the language from the first transcript segment.
- `pre_session_context` is optional (empty allowed); when empty, the assistant prompt omits the context block. `model` is always required.
- `answer_level` may be `null` (no level constraint); it only applies to suggested answers.

## WebSocket Validation

- Binary frames on the audio channel MUST be between 1 and 4096 bytes.
- Frames larger than 4096 bytes MUST close the connection with `WS_FRAME_TOO_LARGE`.
- A second audio connection for the same session MUST close with `WS_ALREADY_CONNECTED`.
- The events channel requires a valid `session_id`.
- The audio channel requires an active session.

## Failure Response Format

- Validation failures use the global error envelope.
- The code is always `VALIDATION_ERROR`.
- `details` contains one entry per failed field.

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The request payload is invalid.",
    "details": {
      "language": "Value must be one of: en, pt."
    }
  }
}
```

## Related Documents

- `DTOs.md`
- `ERROR_HANDLING.md`
- `ENDPOINTS.md`