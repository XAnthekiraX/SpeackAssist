"""Global error envelope and exception handlers.

Contract in docs/backend/ERROR_HANDLING.md:

- Every REST error uses the shape
  ``{"error": {"code", "message", "details"}}``.
- A validator failure populates ``details`` with one entry per failed field.
- Every handled error MUST be logged at ``warning``.
- Every unexpected error MUST be logged at ``error`` with a stack trace.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from speakassist.domain.errors import AppError
from speakassist.logging.json_formatter import EVENT_INTERNAL_ERROR

logger = logging.getLogger("speakassist.api.errors")

VALIDATION_ERROR_CODE = "VALIDATION_ERROR"
VALIDATION_ERROR_MESSAGE = "The request payload is invalid."
INTERNAL_ERROR_CODE = "INTERNAL_ERROR"
INTERNAL_ERROR_MESSAGE = "An unexpected error occurred."


def error_envelope(code: str, message: str, details: dict | None = None) -> dict:
    """Build the global error envelope."""
    return {"error": {"code": code, "message": message, "details": details or {}}}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        logger.warning(
            "Handled domain error",
            extra={"session_id": None, "extra": {"code": exc.code}},
        )
        return JSONResponse(
            status_code=exc.http_status,
            content=error_envelope(exc.code, exc.message),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        details: dict[str, str] = {}
        for error in exc.errors():
            field = ".".join(str(part) for part in error["loc"] if part not in ("body", "query", "path"))
            details[field] = error["msg"]
        logger.warning(
            "Validation error",
            extra={"session_id": None, "extra": {"fields": list(details)}},
        )
        return JSONResponse(
            status_code=422,
            content=error_envelope(VALIDATION_ERROR_CODE, VALIDATION_ERROR_MESSAGE, details),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "Unexpected error",
            exc_info=True,  # noqa: LOG014 - inside the global exception handler
            extra={"event": EVENT_INTERNAL_ERROR, "session_id": None},
        )
        return JSONResponse(
            status_code=500,
            content=error_envelope(INTERNAL_ERROR_CODE, INTERNAL_ERROR_MESSAGE),
        )
