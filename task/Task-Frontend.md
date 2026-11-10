# Task-Frontend.md

> Fuente de verdad del progreso del frontend SpeakAssist.
> Derivado exclusivamente de la documentación en `docs/` (frontend: FRONTEND.md, PAGES.md, COMPONENTS.md, STATE_MANAGEMENT.md, API.md, LAYOUT.md, DESIGN.md, I18N.md, VALIDATIONS.md, USER_FLOW.md, ACCESSIBILITY.md, PERFORMANCE.md, TESTING.md, DEPLOYMENT.md; backend para contratos: DTOs.md, ENDPOINTS.md, ERROR_HANDLING.md).
> Estados: `pendiente` → `en_progreso` → `completada` (y `bloqueada` si falta información).

## Fase B — Captura de audio de sistema (añadida 2026-08-11)

### Problema

El pipeline de transcripción del backend (`WS /api/v1/sessions/{session_id}/audio` → Whisper → eventos `transcript_segment`) y su visualización en el overlay (panel Transcripción) están completos, pero **nunca llega audio al backend**: el componente *Audio Capturer* que la documentación (`docs/backend/INTEGRATIONS.md`) define como componente nativo del host (captura del monitor de PipeWire/PulseAudio) **no existía en ningún repositorio**. Sin él, la sesión se inicia pero no se genera ninguna transcripción.

### Solución

- Componente independiente `audio-capturer/capturer.py` (Python 3 solo stdlib): captura el monitor del sistema con `parec` (fallback `pw-record`), re-muestrea a PCM 16-bit LE mono 16 kHz y envía frames binarios ≤ 4096 bytes por WebSocket al backend.
- Integración en el overlay: al pulsar "Iniciar sesión" el frontend invoca el comando Tauri `start_audio_capture` (spawn del capturador con el `session_id`); al detener la sesión (botón Detener, evento `session_ended` o cierre de la app) se invoca `stop_audio_capture`.

| # | Tarea | Estado |
|---|-------|--------|
| B1 | `audio-capturer/capturer.py`: cliente WebSocket stdlib (RFC 6455: handshake, frames enmascarados, ping/pong, close), detección de `parec`/`pw-record`, monitor `@DEFAULT_MONITOR@` (env `SPEAKASSIST_AUDIO_DEVICE`), frames de 4096 B, reintentos de conexión, cierre limpio al cerrar el servidor o recibir SIGTERM. Registros: `python3 -m py_compile` OK. Riesgo: bajo | completada |
| B2 | Tauri (Rust): comandos `start_audio_capture`/`stop_audio_capture` con estado `Mutex<Option<Child>>`, resolución del script (dev: `CARGO_MANIFEST_DIR/../../audio-capturer`; prod: `bundle.resources`), python ejecutable vía env `SPEAKASSIST_PYTHON`, kill en `RunEvent::ExitRequested`. Registros: `cargo check` OK. Riesgo: bajo | completada |
| B3 | Frontend: `src/api/audioCapture.ts` (wrapper de `invoke` con mensaje de error en español) + `useSession` (iniciar captura tras crear sesión; detener en `stop` y en `session_ended`). Registros: `tsc` OK, Vitest OK. Riesgo: bajo | completada |
| B4 | Tests: `audioCapture.test.ts` (nuevo), mocks de `../api/audioCapture` en `useSession.test.ts` y `App.test.tsx` (assert del arranque/detención y del error visible). Registros: Vitest OK, cobertura sin regresión (hooks branches ≥ 80 %). Riesgo: bajo | completada |

### Notas Fase B

- **Desviación i18n aceptada:** `AUDIO_CAPTURE_START_FAILED_MESSAGE` (en `src/api/audioCapture.ts`) es un texto en español hardcodeado en la capa API (los hooks no tienen acceso al locale). Se documenta aquí como excepción; si se añade selector de idioma, migrar a `es.json`/`en.json`.
- **Cierre del capturador:** el comando Tauri `stop_audio_capture` envía SIGTERM y espera 2 s antes de SIGKILL, para que el capturador cierre el WebSocket y termine `parec` limpiamente. El backend cierra la conexión de audio al detener la sesión, y el capturador sale solo.
- **Race start/stop aceptada:** `startAudioCapture` es fire-and-forget; un stop inmediato tras el inicio puede dejar un capturador huérfano transitorio que recibe `403` (sesión no activa) y sale en ~3 s. Autocurado y sin impacto en la sesión.
- **Verificación E2E (2026-08-11):** con el backend en contenedor y Ollama activo, `capturer.py` conectó al WS de audio, capturó audio real del monitor (`parec`), Whisper transcribió 10 segmentos ("Hello, this is a test of the sea.", "It should transcribe this sentence.", …) emitidos como `transcript_segment`, y tras SIGTERM la sesión terminó automáticamente sin procesos huérfanos.

## Fase C — Reformulación del inicio de sesión (añadida 2026-08-11)

### Problema

El formulario exigía contexto obligatorio y usaba el selector "Idioma de la entrevista". Se reformula: toggle "Añadir contexto" (desactivado por defecto) y selector de traducción "De: X → A: Español" (el origen sigue siendo `auto|en|pt`; el destino es siempre español, sin cambios de API en idiomas).

### Cambios

| # | Tarea | Estado |
|---|-------|--------|
| C1 | `IdleForm`: toggle "Añadir contexto" (off por defecto), `ContextEditor` solo visible al activarlo, `onStart` envía `context: ""` cuando está desactivado, Start habilitado con solo el modelo (y además con contexto cuando el toggle está activo). Registros: `tsc` OK. Riesgo: bajo | completada |
| C2 | `LanguageSelect`: UI "De: [auto|en|pt] → A: Español" (mismo `value`/`onChange`, sin cambios de API). Riesgo: bajo | completada |
| C3 | i18n: nuevas claves `idle.contextToggleLabel`, `idle.translationLabel`, `idle.fromLabel`, `idle.toLabel`, `idle.languageToEs` en `es.json`/`en.json` (paridad). Riesgo: bajo | completada |
| C4 | Tests: `IdleForm.test` (toggle, contexto vacío), `LanguageSelect.test` (dirección), `App.test` (sesión sin contexto + assert payload). Registros: typecheck OK, Vitest OK, cobertura sin regresión. Riesgo: bajo | completada |
| C5 | Docs frontend sincronizados: `API.md`, `COMPONENTS.md`, `PAGES.md`, `USER_FLOW.md`, `I18N.md` + `docs/PROJECT.md`. Riesgo: bajo | completada |

## Fase D — Chat Entrevistador/Yo con traducción en tiempo real (añadida 2026-08-11, actualizada con diseño de chat)

### Problema

El panel activo muestra pregunta/puntos clave con detección automática por pausa y la transcripción colapsable sin traducción. Se reformula con **diseño de chat**: cada intervención es una burbuja que muestra la **transcripción del audio detectado arriba y su traducción en tiempo real debajo** (a la par); el **Entrevistador queda a la izquierda** y **"Yo" (usuario) a la derecha** para distinguir quién habla; un **toggle Entrevistador/Yo** reemplaza la detección por pausa y dispara las sugerencias al pasar a "Yo"; la IA responde como una **burbuja especial de "Asistente IA" en el chat** con los puntos clave en el idioma original **y su traducción al español**. Se añade un selector de modo de traducción (**"Solo última"** / **"Cada segmento"**) para probar ambas estrategias.

### Cambios

| # | Tarea | Estado |
|---|-------|--------|
| D1 | `domain/types.ts`: `SpeakerRole`, `TranslationMode`; `TranscriptSegment.speaker` + `translatedText?`; `SuggestedAnswer.translatedKeyPoints`; `segment_translated` en `EventType`/`ServerEvent` (`speaker`, `translated_key_points`). Riesgo: bajo | completada |
| D2 | `api/sessions.ts`: `setSpeaker` y `setTranslationMode` con mapeo y payloads. Riesgo: bajo | completada |
| D3 | `hooks/useSession.ts`: estado `speaker`/`translationMode`, `setSpeaker` (optimista, surface de `NO_INTERVIEWER_SEGMENT` como lastError), `setTranslationMode`, manejo de `segment_translated` (guarda `translatedText` en el segmento). Riesgo: medio | completada |
| D4 | `ChatView.tsx` + `ChatBubble.tsx` (nuevos): burbujas Entrevistador (izquierda) / Yo (derecha) con nombre/hora, transcripción arriba y traducción debajo, agrupación de segmentos consecutivos del mismo hablante, indicador de transcripción activa y auto-scroll. Riesgo: medio | completada |
| D5 | `AssistantBubble.tsx` (nuevo): burbuja "Asistente IA" con puntos clave original + traducción, estados thinking/failed/ready (ThinkingIndicator, ErrorNotice). Riesgo: medio | completada |
| D6 | `SpeakerToggle.tsx` (nuevo): control segmentado Entrevistador/Yo con `aria-pressed`. Riesgo: bajo | completada |
| D7 | `TranslationModeToggle.tsx` (nuevo): selector "Solo última"/"Cada segmento" con `aria-pressed`. Riesgo: bajo | completada |
| D8 | `ActivePanel.tsx`: composición de chat (toggle, modo traducción, ChatView, burbuja Asistente IA al estar en "Yo" o con sugerencia, Stop). `QuestionCard`/`KeyPointsCard`/`TranscriptSection` **eliminados** (sustituidos por el chat; `formatTime` vive ahora en `ChatBubble`). `App.tsx` actualizado con las nuevas props/callbacks. Riesgo: medio | completada |
| D9 | i18n `es.json`/`en.json`: claves `interviewer`, `me`, `assistant`, `translation`, `latestOnly`, `everySegment`, `noInterviewerSegment`, `speakerToggle`, `translationModeLabel`, `transcribing`, `translationFailed` (paridad). Riesgo: bajo | completada |
| D10 | Tests: `ChatView` (agrupación, traducción, vacío), `ChatBubble` (indirecto), `AssistantBubble`, `SpeakerToggle`, `TranslationModeToggle`, `ActivePanel` (6), `useSession` (speaker/segment_translated/modo), api `sessions` (setSpeaker/setTranslationMode), `App.test` (chat + toggle + modo). Registros: **tsc OK, `vite build` OK (JS 194.67 KB / gz 59.90 KB), Vitest 159 OK**, cobertura components 100 %, hooks 94.6 % stmts / 84 % branches, api 98.3 %. Riesgo: medio | completada |
| D11 | Docs frontend sincronizados: `PAGES.md`, `COMPONENTS.md`, `USER_FLOW.md`, `API.md`, `STATE_MANAGEMENT.md`, `I18N.md`, `DESIGN.md` (sección Chat Design), `VALIDATIONS.md` (sin cambios: sin reglas nuevas de validación de formulario) + `docs/PROJECT.md` (flujo toggle + chat). Riesgo: bajo | completada |

### Notas Fase D

- **Sin cambios de contrato backend** por el diseño de chat: el backend ya etiqueta cada segmento con `speaker` (Fase C) y la burbuja de Asistente IA consume `suggestion_ready` con `key_points` + `translated_key_points`.
- La pregunta del entrevistador no necesita tarjeta aparte: en el chat es la última burbuja de la izquierda.
- El diseño conserva la ventana 380 px; las burbujas usan `max-width` proporcional y `break-words`.
- `useSession` aplica un update optimista del toggle; un `NO_INTERVIEWER_SEGMENT` se muestra como aviso (`lastError`) sin revertir el toggle (el backend mantiene su `speaker_mode`).

## Fase E — Traducción por defecto de todos los segmentos (añadida 2026-08-11)

### Problema

El modo de traducción por defecto era "Solo última" (`latest`, latest-wins): solo el segmento más reciente quedaba traducido. El usuario requiere que **todo el texto transcrito quede traducido** (todos los segmentos), no solo el último.

### Cambios

| # | Tarea | Estado |
|---|-------|--------|
| E1 | `hooks/useSession.ts`: estado inicial de `translationMode` pasa a `"all"` (coherente con el default del backend). Registros: `tsc` OK, Vitest OK. Riesgo: bajo | completada |
| E2 | Docs frontend sincronizados: `STATE_MANAGEMENT.md`, `USER_FLOW.md`, `COMPONENTS.md` (default "Cada segmento"). Riesgo: bajo | completada |

## Fase F — Traducción completa de la transcripción (añadida 2026-08-11)

### Problema

El usuario requiere un bloque único con la traducción completa de la conversación, además de la traducción por segmento (default `all`).

### Cambios

| # | Tarea | Estado |
|---|-------|--------|
| F1 | `api/sessions.ts`: `translateAll(sessionId)` → `POST /sessions/{id}/translate-all`. `domain/types.ts`: `FullTranslationStatus`. Riesgo: bajo | completada |
| F2 | `hooks/useSession.ts`: estado `fullTranslation`/`fullTranslationStatus`/`fullTranslationError` + `translateAll()` (loading/done/failed, reseteo en start/reset). Riesgo: bajo | completada |
| F3 | `components/FullTranslation.tsx` (nuevo): botón "Traducir todo" + panel de traducción completa (idle/loading/done/failed, disabled sin transcripción). Integrado en `ActivePanel` (bajo el chat) y `EndedView` (sobre ActionRow); `App.tsx` cablea las props. i18n `es.json`/`en.json` (paridad): `translateAll`, `translatingAll`, `fullTranslation`, `fullTranslationError`. Riesgo: medio | completada |
| F4 | Tests: `sessions.test` (translateAll), `useSession.test` (éxito/fallo/sin sesión), `FullTranslation.test` (nuevo), `ActivePanel.test` + `EndedView.test` (props nuevas + botón). Registros: tsc OK, **Vitest 169 OK**. Riesgo: medio | completada |
| F5 | Docs frontend sincronizados: `API.md`, `COMPONENTS.md`, `STATE_MANAGEMENT.md`, `USER_FLOW.md`. Riesgo: bajo | completada |
| F6 | **Eliminada (2026-08-11, Fase G):** el usuario descarta la traducción de toda la conversación. Se borran `FullTranslation.tsx`, sus tests, `translateAll`/`fullTranslation*` de `api/sessions.ts`, `useSession` y `App`, las claves i18n `translateAll`/`translatingAll`/`fullTranslation`/`fullTranslationError`, y `POST /sessions/{id}/translate-all` del backend. | completada |

## Fase G — Traducción por burbuja + respuesta única del asistente (añadida 2026-08-11)

### Problema

El usuario redefine el comportamiento:
1. Se elimina "traducir toda la conversación".
2. Al cambiar a "Yo" se debe traducir **la burbuja completa** del entrevistador.
3. "Cada segmento" debe traducir la burbuja completa conforme aparece (todo el resultado, no solo el fragmento nuevo).
4. "Solo última" traduce solo la última burbuja al terminar el turno (cambio a Yo o silencio).
5. Las sugerencias del asistente deben ser **una única respuesta** tomando el contexto (pre-sesión + últimas burbujas), técnica si la pregunta es técnica y con la ventana de contexto si es personal.

### Cambios

| # | Tarea | Estado |
|---|-------|--------|
| G1 | `domain/types.ts`: `SuggestedAnswer` pasa a `answer`/`translatedAnswer` (1 respuesta); `Question` con `answer?`/`translatedAnswer?`; se quitan `FullTranslationStatus` y `translateAll`. Riesgo: bajo | completada |
| G2 | `api/sessions.ts` + `api/config.ts`: se elimina `translateAll`; `ConfigResponse` sin `keyPointsMin/Max`. Riesgo: bajo | completada |
| G3 | `hooks/useSession.ts`: se quitan `fullTranslation`/`translateAll`; `suggestion_ready` aplica `answer`/`translatedAnswer`. Riesgo: medio | completada |
| G4 | `ChatView`/`ChatBubble`: traducción por burbuja — `segment_translated` actualiza la traducción de la burbuja completa; split por pausa (nueva burbuja al detectarse silencio); en modo `latest` solo la última burbuja muestra traducción. Riesgo: medio | completada |
| G5 | `AssistantBubble`: muestra la respuesta única del asistente + su traducción (se eliminan los puntos clave). Riesgo: bajo | completada |
| G6 | `ActivePanel`/`EndedView`/`App`: se eliminan `FullTranslation` y sus props; `EndedView` recibe `segments`+`translationMode` para mostrar el chat. Riesgo: medio | completada |
| G7 | i18n `es.json`/`en.json`: se eliminan `translateAll`/`translatingAll`/`fullTranslation`/`fullTranslationError`; se añade `active.suggestedAnswer`. Riesgo: bajo | completada |
| G8 | Tests actualizados: `sessions.test`, `useSession.test` (suggestion answer/translatedAnswer), `AssistantBubble.test`, `ActivePanel.test`, `EndedView.test`, `ChatView.test`, `App.test`, `models.test`, `i18n.test`. Registros: tsc OK, Vitest OK. Riesgo: medio | completada |
| G9 | Docs frontend sincronizados: `COMPONENTS.md`, `STATE_MANAGEMENT.md`, `API.md`. Riesgo: bajo | completada |

## Resumen del stack (Fase A)

- Tauri v2 (Rust) + React 18 + Vite + TypeScript + Tailwind CSS. Sin router, sin librería de estado.
- Server state en hooks (`useModels`, `useSession`, `useEvents`, `useHotkey`); WebSocket de eventos solo en `useEvents`.
- API base `http://127.0.0.1:8000` vía `VITE_API_BASE_URL`. Casing: backend snake_case → frontend camelCase (`session_id`→`sessionId`, `pre_session_context`→`context`).
- Vistas Idle / Active / Ended derivadas de `session.status`. i18n español por defecto con `es.json`/`en.json` y helper `getT`.
- Ventana always-on-top 380px, draggable por header, collide a Floating Chip 56px, hotkey global `Ctrl+Alt+S` configurable.
- Tests: Vitest + React Testing Library. Cobertura ≥80% en `components`/`hooks`, ≥60% en `api`.
- Raíz: `speakassist-frontend/` (estructura exacta en FRONTEND.md).

## Orden de implementación

| # | Tarea | Estado |
|---|-------|--------|
| 1 | Scaffold base: `package.json`, `tsconfig*.json`, `vite.config.ts`, `tailwind.config.ts`, `postcss.config.js`, `index.html`, `.gitignore`, `src/vite-env.d.ts`, `src/test/setup.ts`. Registros: instalado `npm install` OK (vite 5.4.21, vitest 2.1.9, tailwind 3.4.19, react 18.3.1, tauri api/cli 2.x). Beneficio: base reproducible. Riesgo: bajo | completada |
| 2 | Estructura de carpetas base en `src/` y `src-tauri/` según FRONTEND.md | completada |
| 3 | Dominio: `src/domain/types.ts` (espejo de DTOs backend en camelCase). Incluye `Session`, `Question`, `SuggestedAnswer`, `TranscriptSegment`, `ModelInfo`, `SessionStatusResponse`, `ExportResponse`, `ConfigResponse`, `ServerEvent`, `ApiError` y tipos de estado. Registros: `tsc` OK. Riesgo: bajo | completada |
| 4 | i18n: `src/i18n/index.ts` + `getT(locale, key, params?)` (claves ausentes devuelven la clave; interpolación `{name}`), `locales/es.json` (fuente), `locales/en.json` (paridad de claves). Registros: agrupación `app|idle|active|ended|common`. Riesgo: bajo | completada |
| 5 | Estilos: `src/styles/index.css` (directivas Tailwind + tokens de DESIGN.md: `glass-panel`, `card-surface`, `focus-ring` accent, `chip-elevation`). Riesgo: bajo | completada |
| 6 | Capa API: `client.ts` (base URL vía `VITE_API_BASE_URL`, clase `HttpRequestError`, envoltorio de error del backend, fallo de red → `NETWORK_ERROR`), `models.ts`, `config.ts`, `sessions.ts` (mapeo snake_case→camelCase, `auto→null`). Registros: `tsc` OK. Riesgo: bajo | completada |
| 7 | Hooks: `useModels`, `useEvents` (reconexión, ignorar ids ajenos, sin reconexión tras `session_ended`), `useSession` (lifecycle + dispatch de eventos), `useHotkey` (registro + validación). Registros: `tsc` OK; `useEvents` reconecta solo en cierre inesperado, `register/unregister` vía plugin. Riesgo: bajo | completada |
| 8 | Componentes base: `StatusDot`, `ToggleButton`, `FloatingChip`, `ErrorNotice`, `ThinkingIndicator` (i18n es, SVG inline 16px, tones DESIGN) | completada |
| 9 | IdleForm: `ContextEditor` (counter, max 10000), `LanguageSelect`, `ModelSelect` (loading/empty/error, MB), `HotkeySettings` (popover + captura + validación Ctrl/Alt/Shift+A-Z0-9), `IdleForm` (validación blur/submit, `SESSION_ALREADY_ACTIVE`→aviso, Start disabled sin contexto/modelo) | completada |
| 10 | ActivePanel: `QuestionCard`, `KeyPointsCard` (thinking/failed/ready, aria-live), `TranscriptSection` (colapsable, `mm:ss`, truncado display a 200), `ActivePanel` con Stop | completada |
| 11 | EndedView: `SessionSummary`, `ActionRow` ("Exportar"→"Exportado" y re-exponible), `EndedView` (errores `SESSION_NOT_ENDED`/exportación, última pregunta) | completada |
| 12 | `src/main.tsx` + `src/App.tsx`: estado máquina de vistas por `session.status`, cromado de ventana (header draggable, footer), toggle panel/chip con resize ventana (56px ↔ contenido), always-on-top vía comando, anuncios `aria-live`. Registros: `tsc` OK, `vite build` OK (JS 187 KB / gz 57 KB < 1 MB), `useSession.reset` añadido para Ended→Idle. Riesgo: bajo-medio (resize auto en Wayland) | completada |
| 13 | Tauri: `src-tauri/Cargo.toml`, `tauri.conf.json` (window 380×auto, min 280×160, always-on-top, transparent, sin decoraciones), `capabilities/default.json`, `main.rs`, `lib.rs` (plugin global-shortcut + comando `set_always_on_top`), iconos generados con `tauri icon`. Registros: `cargo check` OK (tauri 2.11.5, webkit2gtk 4.1 presente). App.tsx posiciona la ventana arriba-derecha del monitor primario. Riesgo: bajo | completada |
| 14 | Tests: componentes, hooks, api, integración (fetch mockeado + fake WebSocket). Registros: 107 tests OK; cobertura components 100%, hooks 95.3% stmts / 82.17% branches, api 98.6% stmts; 26 archivos de test. Texto afirmado en español desde `es.json`, sin estilos. `Rebuild` cada iteración. Riesgo: bajo | completada |
| 15 | Validación final: `tsc`, build Vite, Vitest con cobertura, `cargo check` (si deps de sistema presentes). Registros: `tsc --noEmit` OK, `vite build` OK (JS 187.75 KB / gz 57.97 KB < 1 MB), `cargo check` OK (tauri 2.11.5). Riesgo: bajo | completada |

## Fase H — Aplicación única con backend sidecar (añadida 2026-11-10)

### Problema

El overlay Tauri dependía de un backend en contenedor levantado por separado. El objetivo es una sola aplicación: el frontend y el backend se distribuyen en un único artefacto y la app gestiona el ciclo de vida del backend, sin que el usuario arranque servicios.

### Cambios

| # | Tarea | Acción | Estado |
|---|-------|--------|--------|
| H1 | Registrar el binario del backend como `externalBin` en `src-tauri/tauri.conf.json` y ajustar el empaquetado del build. | actualizar | completada |
| H2 | Arrancar el sidecar en `lib.rs` (`setup`) y detenerlo en `RunEvent::ExitRequested`; exponer su estado a la UI si falla el arranque. | actualizar | completada |
| H3 | Health check a `GET /api/v1/config` con reintento acotado antes de habilitar el formulario Idle; mensaje en español si el sidecar no responde. | actualizar | completada |
| H4 | Mantener el Audio Capturer empaquetado como recurso del bundle y validar la resolución de rutas en desarrollo y en producción. | actualizar | completada |
| H5 | Build único (`npm run tauri build`) y verificación del AppImage con el sidecar y el capturador incluidos; sin contenedor. | actualizar | completada |
| H6 | Tests de frontend con backend simulado (fetch/WS mockeados), sin sidecar ni contenedor reales. | actualizar | completada |
| H7 | Sincronizar documentación frontend: `FRONTEND.md`, `API.md`, `DEPLOYMENT.md`, `PAGES.md`, `DESIGN.md`, `TESTING.md`, `USER_FLOW.md`. | actualizar | completada |

### Notas Fase H

- **Decisión de arquitectura:** sidecar de Tauri. El frontend no cambia su contrato: sigue consumiendo `http://127.0.0.1:8000`.
- **Una sola entrada:** el usuario lanza la app; no se levantan servicios por separado.
- **Ollama** sigue siendo requisito del host (servicio local con GPU), no se empaqueta.

## Reglas del ciclo

- Una tarea por iteración; verificar contra la documentación antes de marcar `completada`.
- Ninguna tarea comienza antes de que existan sus prerrequisitos.
- No inventar endpoints, entidades, reglas de negocio ni relaciones.
- La documentación es la única fuente de verdad.