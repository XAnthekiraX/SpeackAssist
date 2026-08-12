# AGENTS.md — SpeakAssist

## Repo state

- This repository contains **only documentation** (`docs/`). No source code, no git repo, no `package.json`/`pyproject.toml` yet.
- The project is in the AI Native Development planning stage. The docs specify the exact code layout that implementation must create at the repo root: `speakassist-backend/` and `speakassist-frontend/` (tree definitions in `docs/backend/BACKEND.md` and `docs/frontend/FRONTEND.md`).

## Source of truth

- `docs/` is the single source of truth. Endpoints, DTOs, business rules, env vars, and flows are already fully specified — never invent them. If a doc is missing something, stop and ask; do not guess.
- Read order: `docs/PROJECT.md` → `docs/backend/BACKEND.md` / `docs/frontend/FRONTEND.md` → the layer-specific docs.
- `docs/validation_report.md` (+ `.json`) records cross-layer consistency findings and accepted exceptions (e.g. field-name mappings). Read it before changing any API contract, and re-run the docs-consistency-validator skill after any contract change.

## Architecture in one shot

- **Backend**: Python 3.12 + FastAPI, runs **inside a container** (Podman default, Docker supported), host networking, binds `127.0.0.1:8000`, base path `/api/v1`. Layered clean architecture grouped by domain. No auth, no DB — sessions are transient in memory and only **one session may be active at a time** (second create → `409 SESSION_ALREADY_ACTIVE`).
- **Frontend**: Tauri v2 (Rust) + React 18 + Vite + TypeScript + Tailwind, runs **on the host**. No routing library, no state-management library. Always-on-top overlay, hotkey `Ctrl+Alt+S`, UI in Spanish by default (i18n via `es.json`/`en.json` locale files).
- **Whisper** (`faster-whisper`, `small`, int8) runs on CPU **inside the container**; **Ollama** runs **on the host** (GPU, 4 GB VRAM, q4 7B-class) at `http://127.0.0.1:11434`. The container never gets the GPU.
- **Audio capturer** is a native host component (PipeWire/PulseAudio monitor), outside the container. Reference implementation: `audio-capturer/capturer.py` (Python 3 stdlib; requires `parec` or `pw-record` on the host). The overlay spawns it automatically through the Tauri commands `start_audio_capture`/`stop_audio_capture`, wrapped in the frontend module `src/api/audioCapture.ts`. Contract: PCM 16-bit LE, mono, 16 kHz, over WS binary frames ≤ 4096 bytes to `WS /api/v1/sessions/{session_id}/audio`.

## Casing & naming contract (easy to get wrong)

- Backend JSON uses **snake_case**; frontend domain types use **camelCase**. The mapping is deterministic and declared in `docs/frontend/API.md` + `docs/backend/DTOs.md`: e.g. `session_id` → `sessionId`, `pre_session_context` → `context`.
- Interview language: frontend `auto|en|pt` ↔ backend `null|en|pt` (`auto` maps to `null`).
- Timestamps: backend sends ISO-8601 strings (and numeric seconds for transcript segments); frontend renders `mm:ss`.

## Commands (defined in docs; not runnable until code exists)

- Backend run (from `speakassist-backend/`): `podman-compose up --build` or `docker compose up --build`.
- Health check: `GET http://127.0.0.1:8000/api/v1/config` → `200`.
- Frontend build (from `speakassist-frontend/`): `npm install && npm run tauri build`; AppImage lands in `src-tauri/target/release/bundle/appimage/`.
- Fedora host deps: `sudo dnf install webkit2gtk4.1-devel gtk3-devel librsvg2-devel`.
- Tests (planned): backend = pytest + pytest-asyncio + respx; must never contact a real Ollama/Whisper; ≥ 80% aggregate coverage, `question_detector` and `markdown_writer` at 100%. Frontend = Vitest + React Testing Library; ≥ 80% on `components`/`hooks`, ≥ 60% on `api`; assert Spanish text from `es.json`, never assert layout styles.

## Env vars

- Backend (all validated at startup in `config.py`): `OLLAMA_BASE_URL` (`http://127.0.0.1:11434`), `WHISPER_MODEL_SIZE` (`small`), `PORT` (`8000`), `LOG_LEVEL`, `EXPORT_DIR` (`/app/exports`), `MAX_CONTEXT_QUESTIONS` (`5`), `PAUSE_QUESTION_THRESHOLD_MS` (`1500`), `MIN_QUESTION_LENGTH` (`2`).
- Frontend: `VITE_API_BASE_URL` (`http://127.0.0.1:8000`), embedded at build time.

## Gotchas

- Closing the audio WS stops the session automatically; the events WS must **not** reconnect after `session_ended` (reconnect only on unexpected close).
- Overlay truncates transcript display at 200 segments — display-only; the session object keeps the full transcript for export.
- Backend modules must not import across application layers directly — use services; API/WS handlers stay thin.
- No DB, no migrations, no secrets. Session data is lost when the backend process stops.