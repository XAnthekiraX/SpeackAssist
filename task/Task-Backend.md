# Task-Backend.md

> Fuente de verdad del progreso del backend SpeakAssist.
> Derivado exclusivamente de la documentación en `docs/` (BACKEND.md, MODULES.md, ENDPOINTS.md, DTOs.md, VALIDATIONS.md, BUSINESS_RULES.md, ERROR_HANDLING.md, LOGGING.md, INTEGRATIONS.md, SECURITY.md, TESTING.md, DEPLOYMENT.md, PROJECT.md).
> Estados: `pendiente` → `en_progreso` → `completada` (y `bloqueada` si falta información).

## Resumen del stack (Fase A)

- Python 3.12, FastAPI + Uvicorn, Pydantic v2, pydantic-settings, faster-whisper (small, int8, CPU), httpx → Ollama, stdlib logging con formatter JSON, pytest + pytest-asyncio + respx.
- Clean Architecture por capas: `api` / `application` / `domain` / `infrastructure` / `logging`.
- Sin base de datos (estado de sesión en memoria), sin autenticación, bind `127.0.0.1:8000`, base path `/api/v1`.
- Raíz del backend: `speakassist-backend/` (estructura definida en BACKEND.md).

## Orden de implementación

| # | Tarea | Estado |
|---|-------|--------|
| 1 | Scaffold del proyecto: estructura de carpetas, `pyproject.toml`, dependencias, carpeta `exports/` | completada |
| 2 | Configuración: `src/speakassist/config.py` (pydantic-settings, todas las variables de DEPLOYMENT.md, validación de arranque) | completada |
| 3 | Logging: `src/speakassist/logging/json_formatter.py` (formato JSON, campos obligatorios de LOGGING.md) | completada |
| 4 | Dominio: `src/speakassist/domain/models.py` (Session, TranscriptSegment, Question, SuggestedAnswer), `domain/events.py` (tipos de payload de eventos) y `domain/errors.py` (errores de dominio) | completada |
| 5 | Infraestructura: `infrastructure/ollama_client.py`, `infrastructure/whisper_engine.py`, `infrastructure/markdown_writer.py` | completada |
| 6 | Módulo Session: `application/session_service.py` (ciclo de vida, invariante sesión única, estado en memoria) + tests | completada |
| 7 | Módulo QuestionDetection: `application/question_detector.py` (pausa + longitud mínima) + tests | completada |
| 8 | Módulo Transcription: `application/transcription_service.py` (buffering PCM, Whisper en secuencia, detección de idioma) + tests | completada |
| 9 | Módulo Assistant: `application/assistant_service.py` (prompt, ventana de contexto, llamada Ollama, parsing) + tests | completada |
| 10 | Módulo Export: `application/export_service.py` (Markdown, naming, EXPORT_DIR) + tests | completada |
| 11 | API schemas (`api/schemas/`) y manejo de errores (`api/errors.py`) | completada |
| 12 | API routes (`api/routes/sessions.py`, `models.py`, `config.py`, `websocket.py`) y `main.py` | completada |
| 13 | Tests de integración (REST + WebSocket con infraestructura mockeada) | completada |
| 14 | Contenedor: `Dockerfile`, `docker-compose.yml` | completada |
| 15 | Validación final: pytest (cobertura >= 80%, question_detector y markdown_writer al 100%), lint/build | completada |

## Fase B — Contexto pre-sesión opcional (añadida 2026-08-11)

### Problema

El overlay reformuló el inicio de sesión: el contexto ya no es obligatorio. El usuario activa el toggle "Añadir contexto" (desactivado por defecto) y solo entonces se envía `pre_session_context` (vacío cuando el toggle está desactivado).

### Cambios

| # | Tarea | Estado |
|---|-------|--------|
| B1 | `api/schemas/session.py`: `pre_session_context` pasa a opcional (`default=""`, trim sin rechazo de vacío). Registros: `test_schemas.py` e integración actualizados; pytest 135 OK. Riesgo: bajo | completada |
| B2 | `application/assistant_service.py`: el prompt omite el bloque `INTERVIEW CONTEXT:` cuando no hay contexto. Registros: test del prompt sin contexto añadido. Riesgo: bajo | completada |
| B3 | Docs backend sincronizados: `VALIDATIONS.md`, `DTOs.md`, `BUSINESS_RULES.md`, `MODULES.md` (contexto opcional / bloque omitido). Riesgo: bajo | completada |

## Fase C — Toggle Entrevistador/Yo y traducción en tiempo real (añadida 2026-08-11)

### Problema

El flujo actual detecta preguntas automáticamente por pausa y no distingue quién habla. Se reformula: un toggle manual **Entrevistador/Yo** reemplaza la detección por pausa; al pasar a "Yo", la última intervención del entrevistador se convierte en la pregunta y se generan las sugerencias; la transcripción se muestra con su **traducción en tiempo real**. Además se añade un selector de modo de traducción (**"solo última"** / **"cada segmento asíncrono"**) para probar ambas estrategias.

### Cambios

| # | Tarea | Estado |
|---|-------|--------|
| C1 | `domain/models.py`: `TranscriptSegment.speaker` ("interviewer" \| "user"), `Session.speaker_mode` (default "interviewer"), `Session.translation_mode` ("latest" \| "all", default "latest") y `Question.segment_id` (referencia interna para no re-registrar la misma intervención). Riesgo: bajo | completada |
| C2 | `domain/events.py`: nuevo evento `segment_translated` (`session_id`, `segment_id`, `translated_text`) y constante `EVENT_SEGMENT_TRANSLATED`; `transcript_segment` incluye `speaker`; `suggestion_ready` incluye `translated_key_points`. Riesgo: bajo | completada |
| C3 | Nuevo `application/translation_service.py`: traduce segmentos a español vía Ollama (modelo de la sesión). Modo `latest`: traduce solo el segmento más reciente (latest-wins). Modo `all`: cola serializada por segmento. Omite segmentos ya en español (`language == "es"`). Fallo → log warning, sin evento. Registros: tests unitarios OK. Riesgo: medio | completada |
| C4 | `application/transcription_service.py`: etiqueta cada segmento con `speaker_mode` actual; deja de invocar `QuestionDetector` (módulo conservado); delega cada segmento en `TranslationService` (`start_session`/`enqueue`/`end_session`). Riesgo: medio | completada |
| C5 | `application/session_service.py`: métodos `set_speaker` (valida activa), `set_translation_mode` y `last_interviewer_segment`. Riesgo: bajo | completada |
| C6 | `application/assistant_service.py`: `start_generation_for_last_interviewer` (fire-and-forget; registra la pregunta con `segment_id`, emite `question_detected` y genera); prompt con marcador `KEY POINTS TRANSLATION:`; `parse_model_output` devuelve `(translated_text, key_points, translated_key_points)` con conteo igualado; `suggestion_ready` incluye `translated_key_points`. Riesgo: medio | completada |
| C7 | API: `POST /api/v1/sessions/{id}/speaker` (body `{speaker}`; al pasar a `user` valida `NO_INTERVIEWER_SEGMENT` y dispara la generación asíncrona) y `POST /api/v1/sessions/{id}/translation-mode` (body `{mode}`). Schemas `SpeakerRequest`/`TranslationModeRequest` en `api/schemas/session.py`; `main.py` cablea `TranslationService`. Riesgo: medio | completada |
| C8 | `domain/errors.py` + `ERROR_HANDLING.md`: nuevo código `NO_INTERVIEWER_SEGMENT` (409). Riesgo: bajo | completada |
| C9 | Export (`markdown_writer`): `### Segment {id} ({speaker})` y sección "Key points translation (ES)". Riesgo: bajo | completada |
| C10 | Tests: `translation_service` (nuevo), `transcription_service` (speaker + hand-off), `assistant_service` (parsing 3 vías + toggle), `session_service`, `domain`, `markdown_writer`, schemas e integración (toggle WS). Registros: **153 pytest OK, cobertura total 94 %** (question_detector y markdown_writer al 100 %). Riesgo: medio | completada |
| C11 | Docs backend sincronizados: `ENDPOINTS.md`, `DTOs.md`, `BUSINESS_RULES.md`, `MODULES.md`, `VALIDATIONS.md`, `ERROR_HANDLING.md`. Riesgo: bajo | completada |

## Fase D — Corrección de transcripción en vivo (añadida 2026-08-11)

### Problema

Dos bugs reportados por el usuario: (1) al iniciar la sesión la transcripción se llena de "YOU YOU YOU" (Whisper alucina habla sobre el silencio del monitor; además el primer segmento fantasma bloquea el idioma de la entrevista y se encola para traducción); (2) tras ~9 segmentos la sesión se cierra sola (el loop del WS de audio bloquea inline en Whisper → el capturador se atasca, su timeout de socket lo mata → el backend auto-detiene la sesión al cerrarse el WS).

### Cambios

| # | Tarea | Estado |
|---|-------|--------|
| D1 | `infrastructure/whisper_engine.py`: gate de silencio por RMS (`SILENCE_RMS_THRESHOLD`, ~-64 dBFS); los chunks casi silenciosos se descartan sin tocar el modelo (sin alucinaciones, sin bloqueo de idioma). Registros: tests nuevos en `test_whisper_engine.py`. Riesgo: bajo | completada |
| D2 | `application/transcription_service.py`: worker ordenado por sesión (cola asíncrona); `process_frame` deja de bloquear en Whisper; errores de transcripción se reportan vía `set_error_handler` y la sesión continúa; helper `flush` para tests. Registros: `test_transcription_service.py` actualizado (+2 tests nuevos). Riesgo: medio | completada |
| D3 | `api/routes/websocket.py`: cablea el error handler (`PROCESSING_ERROR` en eventos + canal de audio, sin cerrar la sesión). Riesgo: bajo | completada |
| D4 | `audio-capturer/capturer.py`: un `socket.timeout` al enviar descarta la trama y continúa (no mata la sesión por backpressure). Riesgo: bajo | completada |
| D5 | Docs backend sincronizados: `INTEGRATIONS.md`, `BUSINESS_RULES.md`, `MODULES.md`. Registros: pytest completo OK. Riesgo: bajo | completada |

## Fase E — Cierre de sesión por ping del WS + traducción completa (añadida 2026-08-11)

### Problema

(1) La sesión seguía cerrándose sola a los ~20-30 s incluso con el worker desacoplado: uvicorn envía un ping WebSocket cada 20 s; `recv_frame` del capturador respondía el pong pero **se quedaba bloqueado esperando la siguiente trama** y moría por su socket timeout de 10 s → el WS se cerraba → auto-stop de la sesión. (2) La traducción en vivo solo traducía el último segmento (modo `latest` por defecto, latest-wins); se requiere que todo el texto transcrito quede traducido.

### Cambios

| # | Tarea | Estado |
|---|-------|--------|
| E1 | `audio-capturer/capturer.py`: `recv_frame` lee UNA trama y devuelve tras el pong (sin bloquear); `socket.timeout` en recepción no es fatal; log también a `/tmp/speakassist-audio-capturer.log` para diagnóstico. Riesgo: bajo | completada |
| E2 | `domain/models.py`: `Session.translation_mode` por defecto `all` (todo segmento se traduce). Riesgo: bajo | completada |
| E3 | Tests backend: `test_domain.py` (default `all`), `test_session_service.py` (setter `latest`↔`all`), `test_translation_service.py` (modo `latest` explícito). Registros: pytest + ruff OK. Riesgo: bajo | completada |
| E4 | Docs backend sincronizados: `BUSINESS_RULES.md`, `MODULES.md`. Riesgo: bajo | completada |

## Fase F — Traducción completa de la transcripción + reintento de generación (añadida 2026-08-11)

### Problema

El usuario requiere que la traducción cubra **toda la transcripción** (cada segmento en vivo — ya default `all` — y además un bloque único con la conversación completa) y reporta `ANSWER_PARSE_ERROR` intermitente al generar sugerencias (el modelo a veces no sigue la estructura exacta).

### Cambios

| # | Tarea | Estado |
|---|-------|--------|
| F1 | `POST /api/v1/sessions/{id}/translate-all`: traduce la transcripción completa (todos los segmentos en orden) a español en una llamada con `num_predict` ampliado (2000). `TranslationService.translate_full_transcript` + `TranslateAllResponse` + error `NO_TRANSCRIPT` (409). Riesgo: medio | completada |
| F2 | `ollama_client.generate`: parámetro `num_predict` configurable (default 500). Riesgo: bajo | completada |
| F3 | `assistant_service`: reintento 1 vez ante `ANSWER_PARSE_ERROR` antes de emitir `suggestion_failed`. Riesgo: bajo | completada |
| F4 | Tests: `translation_service` (translate_full_transcript + vacío), `assistant_service` (reintento OK / reintento fallido), integración (`translate-all` 200 y 409). Registros: 166 pytest OK, ruff limpio. Riesgo: medio | completada |
| F5 | Docs backend sincronizados: `ENDPOINTS.md`, `DTOs.md`, `ERROR_HANDLING.md`, `BUSINESS_RULES.md`, `MODULES.md`, `INTEGRATIONS.md`. Riesgo: bajo | completada |

## Fase G — Tolerancia al parseo de sugerencias (añadida 2026-08-11)

### Problema

El usuario vuelve a reportar `ANSWER_PARSE_ERROR` intermitente al generar sugerencias (Ollama 200 OK, reintento agotado). El parser solo aceptaba viñetas `-`/`*`; los modelos 7B q4 frecuentemente devuelven listas numeradas (`1.`), viñetas unicode (`•`) o envuelven la respuesta en bloques de código, lo que producía `ANSWER_PARSE_ERROR` pese a respetar los marcadores.

### Cambios

| # | Tarea | Estado |
|---|-------|--------|
| G1 | `assistant_service.py`: `_parse_bullets` acepta `-`/`*`/`•`/`·`/`◦` y listas numeradas (`1.`, `1)`, `(1)`); `_strip_code_fence` elimina bloques de código opcionales; se limpian comillas del valor `TRANSLATION:`. Riesgo: bajo | completada |
| G2 | Prompt reforzado: 3-5 puntos, cada uno en su línea con `-`, sin numerar, sin texto extra ni bloques de código. Riesgo: bajo | completada |
| G3 | Tests: parseo numerado, unicode, fences y comillas (`test_assistant_service.py`). Riesgo: bajo | completada |
| G4 | Docs backend sincronizados: `BUSINESS_RULES.md`, `MODULES.md`. Riesgo: bajo | completada |

## Fase H — Traducción por burbuja, 1 respuesta con contexto, sin translate-all (añadida 2026-08-11)

### Problema

El usuario redefine la traducción: (1) eliminar "traducir toda la conversación"; (2) al cambiar a Yo se traduce la burbuja completa; (3) "Cada segmento" debe traducir la burbuja completa en vivo (todo el resultado, no solo el fragmento); (4) "Solo última" traduce solo la última burbuja al terminar el turno (cambio a Yo o silencio); (5) el asistente debe generar UNA respuesta tomando el contexto (pre-sesión + últimas burbujas de la conversación), técnica si la pregunta es técnica y con la ventana de contexto si es personal.

### Cambios

| # | Tarea | Estado |
|---|-------|--------|
| H1 | `translation_service.py`: unidad = burbuja (turno). `all` re-traduce el acumulado en vivo (latest-wins); `latest` traduce solo la última burbuja al fin de turno (on_turn_end/on_silence); fin de turno por cambio de hablante, silencio o pausa; se elimina `translate_full_transcript`. Riesgo: alto | completada |
| H2 | `transcription_service.py`: `on_new_segment(session_id, segment_id, text, language, speaker)` + `on_silence` (chunk mudo) + gap de pausa > umbral; `pause_threshold_seconds` inyectado desde settings. Riesgo: medio | completada |
| H3 | `assistant_service.py`: 1 respuesta (`ANSWER`/`ANSWER TRANSLATION`) con contexto = pre-sesión + últimas `MAX_CONTEXT_QUESTIONS` burbujas; prompt instruye respuesta técnica si es técnica / con contexto si es personal; parser nuevo (TRANSLATION/ANSWER/ANSWER TRANSLATION, MAX_ANSWER_LENGTH 500). Riesgo: alto | completada |
| H4 | API: se elimina `POST /translate-all`, `TranslateAllResponse` y `NO_TRANSCRIPT`; el toggle llama `translation_service.on_turn_end`; `ConfigResponse` sin `key_points_min/max`; `main.py` cablea el umbral de pausa. Riesgo: medio | completada |
| H5 | `domain`: `SuggestedAnswer` {question_id, translated_text, answer, translated_answer}; `SuggestionReadyEvent` con `answer`/`translated_answer`. Riesgo: bajo | completada |
| H6 | `markdown_writer.py`: sección "Suggested answer" + traducción (sin key points). Riesgo: bajo | completada |
| H7 | Tests backend actualizados: translation (burbuja, modos, silencio), assistant (1 respuesta, contexto por burbujas, parser), transcription (hand-off + silencio + pausa), integración (sin translate-all, suggestion_ready nuevo), domain, markdown, config. Riesgo: medio | completada |
| H8 | Docs backend sincronizados: `BUSINESS_RULES.md`, `MODULES.md`, `ENDPOINTS.md`, `DTOs.md`, `ERROR_HANDLING.md`, `INTEGRATIONS.md`, `DEPLOYMENT.md`. Riesgo: bajo | completada |
| H9 | Frontend: eliminar FullTranslation/translateAll; AssistantBubble muestra 1 respuesta + traducción; ChatView divide burbujas por pausa y muestra traducción solo en la última burbuja en modo `latest`; tipos/API/i18n actualizados. Registros: tsc OK, **Vitest 166 OK**. Riesgo: alto | completada |

## Fase I — Exportación como registro del chat con original + traducción (añadida 2026-08-12)

### Problema

El export actual se organiza por sugerencias ("Questions and Answers") y muestra la transcripción como segmentos crudos sueltos. Se requiere exportar el **registro del chat como tal**: burbujas de conversación (turnos de hablante) en orden temporal, cada una con su **texto original y su traducción al español**, en encabezados en español, con las respuestas sugeridas **adjuntas a la burbuja de su pregunta** (decisión del usuario).

### Descubrimiento clave

Las traducciones de burbuja se emitían por WebSocket (`segment_translated`) pero **no se persistían** en la sesión: `TranscriptSegment` no tenía campo de traducción. Sin persistencia el export del chat no podía mostrar las traducciones.

### Cambios

| # | Tarea | Estado |
|---|-------|--------|
| I1 | `domain/models.py`: `TranscriptSegment.translated_text` (str | None, default None); se persiste en el ÚLTIMO segmento de la burbuja (mismo id clave del evento `segment_translated`). Nuevo concepto de dominio `ConversationBubble` + helper compartido `group_conversation_bubbles` (turno de hablante; la traducción de la burbuja es SIEMPRE la de su último segmento, sin traducciones parciales obsoletas) reutilizado por `markdown_writer` y `assistant_service._build_history`. Riesgo: bajo | completada |
| I2 | `application/translation_service.py`: en `_translate()` se persiste la traducción en el segmento `item.segment_id` antes de emitir el evento. Riesgo: bajo | completada |
| I3 | `infrastructure/markdown_writer.py`: export reescrito como **registro del chat** en español (`# Exportación de sesión SpeakAssist`, `## Contexto previo`, `## Registro del chat`): burbujas por turno de hablante (Entrevistador/Candidato) con timestamps `mm:ss`, `**Original (idioma):**` + `**Traducción (ES):**` (cuando existe), sugerencia adjunta a la burbuja de su pregunta (`**Respuesta sugerida:**` + `**Traducción de la respuesta (ES):**`, o `_No se generó respuesta sugerida._`), y anexo defensivo `## Preguntas y respuestas sugeridas` para preguntas huérfanas (sin `segment_id` mapeable). Riesgo: medio | completada |
| I4 | Tests: `test_markdown_writer.py` reescrito (orden de secciones en español, agrupación de burbujas, original+traducción, burbuja sin traducción, pregunta sin respuesta, pregunta huérfana en anexo, sesión sin contexto, sesión vacía), `test_translation_service.py` (persistencia `translated_text` en el último segmento, modo `latest`/`all`/silencio/fallo), `test_domain.py` (default del nuevo campo). Registros: **216 pytest OK, cobertura total 95 %, markdown_writer al 100 %**. Riesgo: medio | completada |
| I5 | Docs backend sincronizados: `BUSINESS_RULES.md` (regla de persistencia + Export Content Order nuevo), `MODULES.md` (Translation/Export), `DTOs.md` (nota `segment_translated`), `TESTING.md` (aserciones markdown_writer), `PROJECT.md`, `README.md`. Riesgo: bajo | completada |

## Fase J — Export separa burbujas por pausa (añadida 2026-08-12)

### Problema

El export unía en un único párrafo todas las burbujas del mismo hablante: `group_conversation_bubbles` agrupaba los segmentos consecutivos del mismo hablante sin respetar las pausas, mientras que el overlay de chat sí parte una burbuja cuando el gap supera `PAUSE_QUESTION_THRESHOLD_MS` (1.5 s). Resultado: el archivo `.md` mostraba un globo gigante (p. ej. `Entrevistador — 0:04–2:14`) con todo el texto concatenado en vez de cada globo con su timestamp.

### Cambios

| # | Tarea | Estado |
|---|-------|--------|
| J1 | `domain/models.py`: `group_conversation_bubbles(segments, pause_threshold_seconds=None)` — cuando el gap entre dos segmentos consecutivos supera el umbral se inicia una burbuja nueva aunque sea el mismo hablante (misma semántica `>` del split en vivo de `transcription_service`). Riesgo: bajo | completada |
| J2 | `markdown_writer.py` + `export_service.py` + `assistant_service.py`: el umbral de pausa se inyecta desde settings (`PAUSE_QUESTION_THRESHOLD_MS` → segundos) vía `ExportService` → `write_export` → `build_markdown` y en `AssistantService` (historial de contexto); `None` conserva la agrupación solo por turno. Riesgo: bajo | completada |
| J3 | Tests: `test_domain.py` (split por pausa, gap igual al umbral sin split, sin umbral), `test_markdown_writer.py` (3 burbujas del mismo hablante 0:00/0:30/1:15 separadas con sus timestamps y traducciones), `test_export_service.py` (servicio con umbral). Riesgo: bajo | completada |
| J4 | Docs backend sincronizados: `BUSINESS_RULES.md` (Export Content Order: split por pausa), `MODULES.md` (Session/Export). Riesgo: bajo | completada |

## Fase K — Traducción "solo última" correcta + orden del toggle (añadida 2026-08-12)

### Problema

(1) El toggle de modo de traducción mostraba "Solo última" antes de "Cada segmento" (el usuario pide el orden inverso). (2) El modo `latest` no funcionaba bien: el toggle Entrevistador/Yo finalizaba la burbuja ANTES de que el worker asíncrono de Whisper transcribiera el backlog de audio → la burbuja traducida quedaba incompleta y la cola de la pregunta aparecía etiquetada como "user" (burbuja fantasma de "Yo"). Además, al cerrar la sesión la última burbuja se perdía: `end_session` cancelaba el worker sin finalizar el turno.

### Cambios

| # | Tarea | Estado |
|---|-------|--------|
| K1 | Frontend `TranslationModeToggle.tsx`: `OPTIONS = ["all", "latest"]` ("Cada segmento" primero, "Solo última" después) + test de orden. Riesgo: bajo | completada |
| K2 | `transcription_service.py`: etiquetado del speaker al RECIBIR el audio (frame-precise: cada trama guarda su speaker; el chunk se etiqueta con el speaker de su primera trama); `_ingest_segment` usa ese speaker en vez de `session.speaker_mode`. `flush` acepta `timeout_seconds`. Riesgo: alto | completada |
| K3 | `routes/sessions.py` `POST /speaker`: `flush` del backlog de transcripción antes de `on_turn_end` → la burbuja finalizada contiene el turno completo. Riesgo: medio | completada |
| K4 | `routes/sessions.py` `POST /stop` + `websocket.py` (finally del WS de audio): `flush` + `on_turn_end` + `wait_idle` (nuevo helper de drenaje con timeout en `translation_service`) antes del teardown → la última burbuja se traduce y persiste en modo `latest` (también en el export). Riesgo: medio | completada |
| K5 | Tests: `test_transcription_service.py` (audio recibido antes del toggle conserva el speaker; orden de etiquetas por recepción), `test_translation_service.py` (última burbuja traducida antes de `end_session`, `wait_idle` con cola vacía). Riesgo: medio | completada |
| K6 | Docs backend sincronizados: `BUSINESS_RULES.md` (etiquetado al recibir, flush en toggle, drenaje en teardown), `MODULES.md` (Transcription/Translation). Riesgo: bajo | completada |

### Notas Fase C

- **Pregunta = última intervención del entrevistador**: `Question.segment_id` evita re-registrar el mismo segmento; un segundo toggle sobre la misma intervención emite `QUESTION_ALREADY_ANSWERED` (regla existente).
- **Traducción en vivo**: el evento `segment_translated` llega asíncronamente después de `transcript_segment`; la UI debe mapearlo por `segment_id`.
- **Env vars de pausa** (`PAUSE_QUESTION_THRESHOLD_MS`, `MIN_QUESTION_LENGTH`) y el módulo `QuestionDetector` se conservan pero quedan fuera del pipeline (detección por toggle).

## Fase L — Consolidación en aplicación única (sidecar de Tauri) (añadida 2026-11-10)

### Problema

El backend se ejecutaba como contenedor independiente (Podman/Docker) que el usuario debía levantar aparte del frontend Tauri. El objetivo es una sola aplicación: el backend Python/FastAPI se empaqueta como sidecar de Tauri y la aplicación lo arranca y detiene automáticamente. Ollama sigue siendo un servicio local externo del host (GPU), y el audio capturer sigue siendo un componente nativo del host lanzado por la app.

### Cambios

| # | Tarea | Acción | Estado |
|---|-------|--------|--------|
| L1 | Empaquetar el backend como binario autocontenido y registrarlo como sidecar en `src-tauri/tauri.conf.json` (`externalBin`), con el naming por target triple. | actualizar | completada |
| L2 | Ajustar `config.py`: `EXPORT_DIR` por defecto al directorio de datos del usuario (`~/.local/share/speakassist/exports`) y caché de Whisper en directorio de usuario; eliminar dependencias de rutas `/app`. | actualizar | completada |
| L3 | Ciclo de vida del sidecar desde Tauri: arranque en `setup`, espera de disponibilidad en `127.0.0.1:8000`, terminación limpia en `RunEvent::ExitRequested` (sin procesos huérfanos). | actualizar | completada |
| L4 | Mantener sin cambios el contrato REST/WS en `127.0.0.1:8000` con base path `/api/v1`; verificar CORS para `tauri://localhost`. | actualizar | completada |
| L5 | Tests: pytest sin contenedor (mocks de Ollama/Whisper) y smoke test de arranque del sidecar que valide `GET /api/v1/config` → 200. | actualizar | completada |
| L6 | Retirar `Dockerfile` y `docker-compose.yml` del flujo de release; conservarlos solo como herramienta opcional de desarrollo. | actualizar | completada |
| L7 | Sincronizar documentación backend: `BACKEND.md`, `DEPLOYMENT.md`, `INTEGRATIONS.md`, `SECURITY.md`, `BUSINESS_RULES.md`, `DTOs.md`. | actualizar | completada |

### Notas Fase L

- **Decisión de arquitectura:** sidecar de Tauri (no reescritura en Rust, no PyO3). Menor riesgo y reutiliza el backend existente.
- **Ollama** permanece fuera de la aplicación (servicio local del host en `127.0.0.1:11434`); no se empaqueta.
- **Audio Capturer** sigue siendo un componente nativo del host, empaquetado como recurso del bundle y lanzado por comandos Tauri (`start_audio_capture`/`stop_audio_capture`).
- El puerto `8000` se mantiene en `127.0.0.1` y no se expone a interfaces externas.

## Reglas del ciclo

- Una tarea por iteración; verificar contra la documentación antes de marcar `completada`.
- Ninguna tarea comienza antes de que existan sus prerrequisitos.
- No inventar endpoints, entidades, reglas de negocio ni relaciones.
- La documentación es la única fuente de verdad.
