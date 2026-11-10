<div align="center">
  <img src="speakassist-frontend/src/assets/Logo.png" alt="SpeakAssist Logo" width="200" />
</div>

# SpeakAssist

> Asistente de escritorio para entrevistas de trabajo en tiempo real. Captura el audio del sistema, transcribe el habla de la entrevista continuamente, traduce la pregunta al español y genera sugerencias de respuesta estructuradas utilizando modelos de IA locales.

## 📑 Índice

- [📋 Descripción General](#-descripción-general)
- [🏗️ Arquitectura del Sistema](#️-arquitectura-del-sistema)
- [🛠️ Requisitos del Sistema](#️-requisitos-del-sistema)
- [📂 Estructura del Proyecto](#-estructura-del-proyecto)
- [🚀 Instalación y Puesta en Marcha](#-instalación-y-puesta-en-marcha)
- [📖 Modo de Uso](#-modo-de-uso)
- [⚙️ Variables de Entorno](#️-variables-de-entorno)
- [🧪 Pruebas y Calidad de Código](#-pruebas-y-calidad-de-código)
- [📄 Licencia](#-licencia)

---

## 📋 Descripción General

**SpeakAssist** es una herramienta de asistencia continua diseñada para ayudarte durante entrevistas técnicas en inglés o portugués. Procesa todo el audio en tu propio equipo garantizando privacidad absoluta (el audio de la entrevista jamás se envía a servicios externos en la nube).

### Características Principales

- 🎙️ **Captura de Audio Nativa:** Captura el audio de la llamada desde el sistema (PipeWire/PulseAudio) sin depender de la plataforma de la entrevista (Meet, Zoom, Teams, etc.).
- ⚡ **Transcripción en Tiempo Real:** Detección de idioma y transcripción continua utilizando `faster-whisper` (`small`, int8) ejecutado en CPU.
- 💬 **Traducción Inmediata:** Traducción del transcript en tiempo real al español.
- 🎯 **Detección de Preguntas y Sugerencias:** Conmutador manual *Entrevistador / Yo* para seleccionar la pregunta y generar una respuesta sugerida única y contextual (en el idioma de la entrevista y su traducción al español).
- 🧠 **Contexto Pre-Sesión:** Inyección de tu perfil (rol, stack, proyectos, nivel CEFR A1-C2) en el prompt de generación.
- 🖥️ **Interfaz Overlay Superpuesta:** Aplicación flotante *Always-on-Top* creada con Tauri v2 + React, plegable a un chip Flotante de 56px y conmutarle mediante el atajo de teclado `Ctrl+Alt+S`. En Wayland se implementa como superficie `wlr-layer-shell` de nivel `overlay`, por encima de ventanas normales y de Quickshell, sin decoraciones ni entrada en la barra de tareas.
- 📄 **Exportación a Markdown:** Guarda el registro completo del chat (burbujas con texto original y su traducción al español, timestamps `mm:ss`, contexto previo y respuestas sugeridas adjuntas a su pregunta) en un archivo `.md`.
- 🔒 **Procesamiento 100% Local:** Aplicación única de escritorio con el backend empaquetado como sidecar y IA local mediante **Ollama** en la GPU del host.

---

## 🏗️ Arquitectura del Sistema

El proyecto es **una sola aplicación de escritorio**. El backend se empaqueta como sidecar y la app lo arranca y detiene:

```text
┌─────────────────────────────────────────────────────────────────┐
│                      APLICACIÓN (Tauri v2)                      │
│                                                                 │
│  ┌──────────────────────┐           ┌────────────────────────┐  │
│  │ Audio Capturer       │  WS PCM   │ Overlay Interface      │  │
│  │ (parec / pw-record)  ├──────────►│ (React + TypeScript)   │  │
│  └──────────┬───────────┘  16kHz    └──────────┬─────────────┘  │
│             │                                  │                │
│             └───────────┐          ┌───────────┘                │
│                         │ WS / HTTP│ REST / WS                  │
│                         ▼          ▼                            │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │         BACKEND SIDECAR (proceso gestionado por Tauri)    │  │
│  │                                                           │  │
│  │   FastAPI (Python 3.12) Base Path: /api/v1               │  │
│  │   ├── Whisper Service (CPU / faster-whisper small)        │  │
│  │   ├── Session & Assistant Services                        │  │
│  │   └── Export Service                                      │  │
│  └──────────────────────────┬────────────────────────────────┘  │
│                             │ HTTP (127.0.0.1:11434)            │
└─────────────────────────────┼───────────────────────────────────┘
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ Ollama (servicio local del host - GPU - modelos 7B / q4)        │
└─────────────────────────────────────────────────────────────────┘
```

1. **Audio Capturer (host):** Componente nativo en Python (`audio-capturer/capturer.py`) que lee el monitor de audio de PipeWire/PulseAudio y transmite tramas PCM 16-bit mono 16kHz vía WebSockets. Lo lanza la app.
2. **Backend sidecar:** FastAPI en Python 3.12 (`speakassist-backend`), empaquetado como sidecar de Tauri. Procesa la transcripción con Whisper en CPU y orquesta Ollama y la traducción. Escucha en `127.0.0.1:8000`; la app lo arranca y lo detiene automáticamente.
3. **Ollama (host):** Servicio local externo que aprovecha la GPU (requiere ~4 GB VRAM) en `http://127.0.0.1:11434`. No se empaqueta con la aplicación.
4. **Overlay (Tauri):** Aplicación de escritorio Tauri v2 (`speakassist-frontend`) con React, TypeScript y Tailwind CSS. Superficie flotante siempre visible (capa `overlay` de `wlr-layer-shell` en Wayland; ventana *always-on-top* clásica en X11).

---

## 🛠️ Requisitos del Sistema

| Componente | Requisito |
|---|---|
| **SO** | Linux (probado en Fedora / Ubuntu, Wayland y X11) |
| **Python** | 3.12+ en el host (capturador de audio y backend sidecar) |
| **Node.js** | v18+ (para el frontend Tauri) |
| **Rust** | Stable (necesario para compilar Tauri v2) |
| **Ollama** | Instalado y ejecutándose en el host (`http://127.0.0.1:11434`) con un modelo 7B (ej. `llama3`, `mistral`, `qwen2.5`) |
| **Captura de audio** | `parec` (pulseaudio-utils) o `pw-record` (pipewire-tools) |

**Dependencias del host:**

Fedora:
```bash
sudo dnf install webkit2gtk4.1-devel gtk3-devel librsvg2-devel pulseaudio-utils
# Opcional en Wayland: capa overlay real (se carga por dlopen, sin -devel)
sudo dnf install gtk-layer-shell
```

Ubuntu/Debian:
```bash
sudo apt install libwebkit2gtk-4.1-dev build-essential curl wget file libxdo-dev \
  libssl-dev libayatana-appindicator3-dev librsvg2-dev pulseaudio-utils
# Opcional en Wayland
sudo apt install libgtk-layer-shell0
```

> En Hyprland, el desenfoque de cristal de las capas no se aplica a superficies que no son ventanas. Si quieres mantenerlo, añade `layerrule = blur, speakassist` a `hyprland.conf`.

---

## 📂 Estructura del Proyecto

```text
SpeakAssist/
├── audio-capturer/        # Script nativo de captura de audio del host (PipeWire/Pulse)
│   └── capturer.py
├── speakassist-backend/   # Backend Python 3.12 / FastAPI (empaquetado como sidecar)
│   ├── src/speakassist/   # Código fuente del backend (API, Servicios, Dominio)
│   ├── tests/             # Tests unitarios e integración (pytest)
│   ├── exports/           # Exportaciones .md en desarrollo
│   ├── Dockerfile         # Opcional, solo desarrollo
│   └── docker-compose.yml # Opcional, solo desarrollo
├── speakassist-frontend/  # App Tauri v2 + React 18 + TypeScript + Tailwind
│   ├── src/               # Componentes React, hooks, API y traducciones (i18n)
│   └── src-tauri/         # Configuración y código fuente Rust de Tauri
├── docs/                  # Documentación detallada del proyecto (Source of Truth)
├── AGENTS.md              # Guía de estado e instrucciones para agentes
└── README.md              # Este archivo
```

---

## 🚀 Instalación y Puesta en Marcha

La aplicación es **una sola pieza**: `Ollama` es el único servicio local que debes arrancar tú. La app lanza automáticamente el backend sidecar y el capturador de audio.

### 0. Clonar el repositorio

```bash
git clone https://github.com/XAnthekiraX/SpeackAssist
cd SpeakAssist
```

---

### 1. Iniciar el Servidor Ollama (Host)

Asegúrate de que Ollama esté corriendo en tu máquina con acceso a la GPU:

```bash
ollama serve
```

Verifica los modelos disponibles:
```bash
ollama list
```

Si no tienes ninguno, descarga uno compatible (por ejemplo, `qwen2.5`):
```bash
ollama pull qwen2.5
```

> El servidor debe quedar escuchando en `http://127.0.0.1:11434`.

---

### 2. Compilar y Ejecutar la Aplicación

Navega a la carpeta del frontend, crea el `.env` opcional e instala las dependencias:

```bash
cd speakassist-frontend
cp .env.example .env
npm install
```

**Modo desarrollo** — lanza Vite + la ventana Tauri (y arranca el backend sidecar):

```bash
npm run tauri dev
```

**Compilar para producción (AppImage):**

```bash
npm run tauri build
```

El instalable se genera en `src-tauri/target/release/bundle/appimage/` e incluye el backend sidecar y el capturador.

> No hay que levantar ningún servicio backend por separado: la app lo inicia en `http://127.0.0.1:8000` y lo detiene al cerrarse.

---

### 3. Capturador de Audio (Host)

El capturador es un script de Python 3 (`audio-capturer/capturer.py`) que lee el monitor de audio del sistema (PipeWire/PulseAudio). La app lo invoca sola; para probarlo manualmente:

```bash
python3 audio-capturer/capturer.py --session <session_id>
```

**Requisito:** tener instalado `parec` (pulseaudio-utils) o `pw-record` (pipewire-tools).

**Variables de entorno del capturador:**

| Variable | Descripción | Valor por defecto |
|---|---|---|
| `SPEAKASSIST_BACKEND_URL` | URL base del backend | `http://127.0.0.1:8000` |
| `SPEAKASSIST_AUDIO_DEVICE` | Fuente/monitor PulseAudio | `@DEFAULT_MONITOR@` |
| `SPEAKASSIST_PYTHON` | Ejecutable de Python usado por el overlay | `python3` |

---

### Resumen del orden de arranque

1. `ollama serve` (y asegurar un modelo descargado)
2. `cd speakassist-frontend && npm install && npm run tauri dev` (o lanzar el AppImage)
3. En la app: selecciona idioma y modelo → **Iniciar Sesión**

> Al pulsar **Iniciar Sesión**, la app arranca el backend sidecar y lanza automáticamente `audio-capturer/capturer.py`. Al cerrar la app se detienen ambos.

---

## 📖 Modo de Uso

1. **Estado Inactivo (Idle View):**
   - Selecciona el idioma de la entrevista (Auto, Inglés o Portugués).
   - Elige el modelo de Ollama a utilizar (cargado automáticamente desde `ollama list`).
   - *(Opcional)* Activa la opción **Añadir contexto** para escribir tu rol, stack técnico, detalles del proyecto y ajustar tu nivel CEFR (A1–C2).
   - Haz clic en **Iniciar Sesión**.

2. **Estado Activo (Active View):**
   - El sistema comenzará a capturar el audio del sistema y a mostrar la transcripción en burbujas en tiempo real en español.
   - Utiliza el selector **Entrevistador / Yo** para marcar quién habla.
   - Al cambiar a "Yo", la última intervención del entrevistador se procesa como pregunta, generando una respuesta sugerida única y contextual.
   - Puedes alternar la visibilidad de la ventana en cualquier momento con `Ctrl+Alt+S` o minimizarla a un **Chip Flotante** draggable.

3. **Finalizar y Exportar (Ended View):**
   - Haz clic en **Detener Sesión**.
   - Haz clic en **Exportar Sesión** para generar un archivo Markdown completo en el directorio `EXPORT_DIR` (por defecto `~/.local/share/speakassist/exports/`).

---

## ⚙️ Variables de Entorno

### Backend (`speakassist-backend/.env`)

| Variable | Valor por defecto | Descripción |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | URL del servicio Ollama en el host |
| `WHISPER_MODEL_SIZE` | `small` | Tamaño del modelo Whisper (`tiny`, `base`, `small`, `medium`) |
| `PORT` | `8000` | Puerto del servidor FastAPI |
| `LOG_LEVEL` | `INFO` | Nivel de logs (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `EXPORT_DIR` | `~/.local/share/speakassist/exports` | Ruta donde se guardan los exports |
| `MAX_CONTEXT_QUESTIONS` | `5` | Número de preguntas previas para la ventana de contexto |
| `PAUSE_QUESTION_THRESHOLD_MS` | `1500` | Umbral de pausa en ms |
| `MIN_QUESTION_LENGTH` | `2` | Longitud mínima de palabras para procesar una pregunta |

### Frontend (`speakassist-frontend/.env`)

| Variable | Valor por defecto | Descripción |
|---|---|---|
| `VITE_API_BASE_URL` | `http://127.0.0.1:8000` | URL base de la API del Backend |

---

## 🧪 Pruebas y Calidad de Código

### Backend
Para ejecutar las pruebas del backend con `pytest`:
```bash
cd speakassist-backend
pytest --cov=src/speakassist
```

### Frontend
Para ejecutar los tests del frontend con `Vitest`:
```bash
cd speakassist-frontend
npm run test
```

---

## 📄 Licencia

Este proyecto es privado y desarrollado para uso personal y demostración técnica. Todos los derechos reservados.
