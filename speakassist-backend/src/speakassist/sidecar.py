"""Sidecar entry point.

Runs the FastAPI application as a self-contained process bundled with the
Tauri desktop app (docs/backend/DEPLOYMENT.md, "Sidecar Build"):

- Binds ``127.0.0.1`` on ``PORT`` (default ``8000``).
- Exposes the API under ``/api/v1``.
- Is started and terminated by the Tauri app; it is never launched by hand.

Kept separate from ``main.py`` so the packaged binary has a stable entry
point regardless of how uvicorn resolves the application object.
"""

from __future__ import annotations

import logging

import uvicorn

from speakassist.config import Settings
from speakassist.main import app

logger = logging.getLogger("speakassist.sidecar")

HOST = "127.0.0.1"


def main() -> None:  # pragma: no cover - exercised by tests/test_sidecar_smoke.py
    """Run the backend until the parent process terminates it."""
    settings = Settings()
    logger.info(
        "starting sidecar",
        extra={"event": "sidecar_start", "host": HOST, "port": settings.port},
    )
    uvicorn.run(
        app,
        host=HOST,
        port=settings.port,
        log_config=None,
        access_log=False,
    )


if __name__ == "__main__":  # pragma: no cover
    main()
