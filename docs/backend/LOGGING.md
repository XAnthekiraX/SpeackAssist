# Logging
> Logging contract for the SpeakAssist backend.

## Purpose

- Defines structured logging.
- Defines log levels, fields, and correlation.

## Scope

Includes:

- JSON log format.
- Log levels.
- Correlation fields.

Excludes:

- Metrics and tracing systems. They are not part of the MVP.

## Definitions

- `Event` = The business or system action being logged.
- `Session id` = Correlation value for a session.

## Format

- All logs MUST be JSON objects, one per line.
- All logs MUST pass through the JSON formatter in `logging/json_formatter.py`.

Required fields:

| Field | Meaning |
|-------|---------|
| `ts` | RFC 3339 timestamp |
| `level` | Log level, uppercase |
| `logger` | Logger name |
| `event` | Stable event identifier |
| `message` | Human-readable description |
| `session_id` | Session id or `null` |
| `extra` | Optional structured context object |

## Log Levels

- Level is set by `LOG_LEVEL`.
- Default level is `info`.
- Levels: `debug`, `info`, `warning`, `error`.

## Events

Required event identifiers:

| Event | Level | Context fields |
|-------|-------|----------------|
| session_started | info | session_id, language, model |
| session_stopped | info | session_id |
| audio_ws_connected | debug | session_id |
| audio_ws_closed | debug | session_id |
| segment_transcribed | debug | session_id, segment_id, language |
| question_detected | info | session_id, question_id |
| suggestion_requested | debug | session_id, question_id, model |
| suggestion_ready | info | session_id, question_id, key_points_count |
| suggestion_failed | warning | session_id, question_id, code |
| export_generated | info | session_id, file_name |
| ollama_unavailable | warning | details |
| internal_error | error | stack trace in `extra` |

## Correlation

- `session_id` is the correlation key for all session-scoped logs.
- For startup and configuration logs, `session_id` is `null`.

## Rules

- A log line MUST NOT contain raw prompt text.
- A log line MUST NOT contain raw audio data.
- A log line MUST NOT contain the pre-session context when it exceeds 200 characters; log a truncated prefix instead.
- Every handled error logs at `warning`. Every unexpected error logs at `error`.

## Related Documents

- `ERROR_HANDLING.md`
- `DEPLOYMENT.md`