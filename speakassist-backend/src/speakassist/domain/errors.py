"""Domain errors.

Maps to the error code table in docs/backend/ERROR_HANDLING.md. Application
services raise these; the API boundary translates them into the global error
envelope and HTTP status codes.
"""

from __future__ import annotations


class AppError(Exception):
    """Base domain error with a stable machine-readable code."""

    code: str = "INTERNAL_ERROR"
    http_status: int = 500
    message: str = "An unexpected error occurred."

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.message)
        if message:
            self.message = message


class SessionNotFoundError(AppError):
    code = "SESSION_NOT_FOUND"
    http_status = 404
    message = "The session does not exist."


class SessionAlreadyActiveError(AppError):
    code = "SESSION_ALREADY_ACTIVE"
    http_status = 409
    message = "A session is already running."


class SessionNotActiveError(AppError):
    code = "SESSION_NOT_ACTIVE"
    http_status = 409
    message = "The session is not active for this operation."


class NoInterviewerSegmentError(AppError):
    code = "NO_INTERVIEWER_SEGMENT"
    http_status = 409
    message = "No interviewer segment has been recorded yet."


class SessionNotEndedError(AppError):
    code = "SESSION_NOT_ENDED"
    http_status = 409
    message = "Export requires an ended session."


class ModelNotFoundError(AppError):
    code = "MODEL_NOT_FOUND"
    http_status = 404
    message = "The selected model is not present in Ollama."


class OllamaUnavailableError(AppError):
    code = "OLLAMA_UNAVAILABLE"
    http_status = 503
    message = "Ollama is not reachable."


class OllamaTimeoutError(AppError):
    code = "OLLAMA_TIMEOUT"
    http_status = 504
    message = "Ollama request exceeded the timeout."


class ExportError(AppError):
    code = "EXPORT_ERROR"
    http_status = 500
    message = "The Markdown file could not be written."


class TranscriptionError(AppError):
    code = "TRANSCRIPTION_ERROR"
    http_status = 500
    message = "Whisper failed to transcribe the audio."


class AnswerParseError(AppError):
    code = "ANSWER_PARSE_ERROR"
    http_status = 500
    message = "The model output could not be parsed."


# Error codes available on the WebSocket events channel only.
QUESTION_ALREADY_ANSWERED = "QUESTION_ALREADY_ANSWERED"
WS_ALREADY_CONNECTED = "WS_ALREADY_CONNECTED"
WS_FRAME_TOO_LARGE = "WS_FRAME_TOO_LARGE"
