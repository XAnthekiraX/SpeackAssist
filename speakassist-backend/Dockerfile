# SpeakAssist backend container.
#
# DEVELOPMENT ONLY. It is not part of the release flow: the app ships the
# backend as a Tauri sidecar built with `scripts/build_sidecar.py` and started
# by the desktop app itself (docs/backend/DEPLOYMENT.md). This file exists only
# so the backend can be run standalone while developing.
#
# Requirements per docs/backend/DEPLOYMENT.md:
# - Base image python:3.12-slim
# - Install faster-whisper CPU dependencies (ctranslate2)
# - Install the project in editable layout from pyproject.toml
# - Expose port 8000
# - Working directory /app

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# faster-whisper CPU dependencies (ctranslate2 wheels).
RUN pip install --upgrade pip && \
    pip install "ctranslate2>=4.0" "tokenizers>=0.19"

COPY pyproject.toml ./
COPY src ./src

RUN pip install -e .

EXPOSE 8000

CMD ["uvicorn", "speakassist.main:app", "--host", "127.0.0.1", "--port", "8000"]
