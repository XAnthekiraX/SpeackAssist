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
- 🎯 **Detección de Preguntas y Sugerencias:** Conmutador manual *Entrevistador / Yo* para seleccionar la pregunta y generar respuestas en 3 a 5 puntos clave (en el idioma de la entrevista y su traducción al español).
- 🧠 **Contexto Pre-Sesión:** Inyección de tu perfil (rol, stack, proyectos, nivel CEFR A1-C2) en el prompt de generación.
- 🖥️ **Interfaz Overlay Superpuesta:** Aplicación flotante *Always-on-Top* creada con Tauri v2 + React, plegable a un chip Flotante de 56px y conmutarle mediante el atajo de teclado `Ctrl+Alt+S`.
- 📄 **Exportación a Markdown:** Guarda el registro completo del chat (burbujas con texto original y su traducción al español, timestamps `mm:ss`, contexto previo y respuestas sugeridas adjuntas a su pregunta) en un archivo `.md`.
- 🔒 **Procesamiento 100% Local:** Ejecución containerizada del core con IA local mediante **Ollama** en la GPU del host.

---

## 🏗️ Arquitectura del Sistema

El proyecto sigue una arquitectura desacoplada por capas:

```text
┌─────────────────────────────────────────────────────────────────┐
│                      SISTEMA HOST (Linux)                       │
│                                                                 │
│  ┌──────────────────────┐           ┌────────────────────────┐  │
│  │ Audio Capturer       │  WS PCM   │ Overlay Interface      │  │
│  │ (parec / pw-record)  ├──────────►│ (Tauri v2 + React)     │  │
│  └──────────┬───────────┘  16kHz    └──────────┬─────────────┘  │
│             │                                  │                │
│             └───────────┐          ┌───────────┘                │
│                         │ WS / HTTP│ REST / WS                  │
│                         ▼          ▼                            │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │                  CONTENEDOR (Podman / Docker)             │  │
│  │                                                           │  │
│  │   FastAPI (Python 3.12) Base Path: /api/v1               │  │
│  │   ├── Whisper Service (CPU / faster-whisper small)        │  │
│  │   ├── Session & Assistant Services                        │  │
│  │   └── Export Service                                      │  │
│  └──────────────────────────┬────────────────────────────────┘  │
│                             │                                   │
│                             │ HTTP (127.0.0.1:11434)            │
│                             ▼                                   │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │ Ollama (Host GPU - Modelos 7B / q4)                       │  │
│  └───────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

1. **Audio Capturer (Host):** Componente nativo en Python (`audio-capturer/capturer.py`) que lee el monitor de audio de PipeWire/PulseAudio y transmite tramas PCM 16-bit mono 16kHz vía WebSockets.
2. **Backend Core (Contenedor):** FastAPI en Python 3.12 (`speakassist-backend`). Procesa la transcripción con Whisper en CPU y orquesta la interacción con Ollama y la traducción. Se ejecuta en Podman/Docker exponiendo el puerto `8000` en `127.0.0.1`.
3. **Ollama (Host):** Servidor LLM corriendo en el host que aprovecha la GPU (requiere ~4 GB VRAM). Expone la API en `http://127.0.0.1:11434`.
4. **Overlay Frontend (Host):** Aplicación de escritorio Tauri v2 (`speakassist-frontend`) construida con React, TypeScript y Tailwind CSS. Se ejecuta en el host como una ventana siempre visible sobre otras aplicaciones.

---

## 🛠️ Requisitos del Sistema

| Componente | Requisito |
|---|---|
| **SO** | Linux (probado en Fedora / Ubuntu, Wayland y X11) |
| **Docker** | Podman (recomendado) o Docker con Compose |
| **Python** | 3.12+ en el host (capturador de audio) y dentro del contenedor |
| **Node.js** | v18+ (para el frontend Tauri) |
| **Rust** | Stable (necesario para compilar Tauri v2) |
| **Ollama** | Instalado y ejecutándose en el host (`http://127.0.0.1:11434`) con un modelo 7B (ej. `llama3`, `mistral`, `qwen2.5`) |
| **Captura de audio** | `parec` (pulseaudio-utils) o `pw-record` (pipewire-tools) |

**Dependencias del host:**

Fedora:
```bash
sudo dnf install webkit2gtk4.1-devel gtk3-devel librsvg2-devel pulseaudio-utils
```

Ubuntu/Debian:
```bash
sudo apt install libwebkit2gtk-4.1-dev build-essential curl wget file libxdo-dev \
  libssl-dev libayatana-appindicator3-dev librsvg2-dev pulseaudio-utils
```

---

## 📂 Estructura del Proyecto

```text
SpeakAssist/
├── audio-capturer/        # Script nativo de captura de audio del host (PipeWire/Pulse)
│   └── capturer.py
├── speakassist-backend/   # Core en Python 3.12 / FastAPI (Containerized)
│   ├── src/speakassist/   # Código fuente del backend (API, Servicios, Dominio)
│   ├── tests/             # Tests unitarios e integración (pytest)
│   ├── exports/           # Directorio donde se guardan las exportaciones .md
│   ├── Dockerfile
│   └── docker-compose.yml
├── speakassist-frontend/  # Overlay Tauri v2 + React 18 + TypeScript + Tailwind
│   ├── src/               # Componentes React, hooks, API y traducciones (i18n)
│   └── src-tauri/         # Configuración y código fuente Rust de Tauri
├── docs/                  # Documentación detallada del proyecto (Source of Truth)
├── AGENTS.md              # Guía de estado e instrucciones para agentes
└── README.md              # Este archivo
```

---

## 🚀 Instalación y Puesta en Marcha

El proyecto tiene **4 piezas** que deben arrancar en este orden: `Ollama` (host), `speakassist-backend` (contenedor), `speakassist-frontend` (host) y `audio-capturer` (host, lo invoca automáticamente el frontend).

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

### 2. Levantar el Backend (Contenedor)

Navega a la carpeta del backend. Opcional: crea el `.env` copiando el ejemplo (todas las variables tienen valor por defecto, el backend arranca incluso sin `.env`):

```bash
cd speakassist-backend
cp .env.example .env
```

Ejecuta el contenedor mediante Podman o Docker:

```bash
# Opción A: Con Podman Compose (Recomendado en Fedora)
podman-compose up --build

# Opción B: Con Docker Compose
docker compose up --build
```

El servidor estará escuchando en `http://127.0.0.1:8000`. Puedes verificar el estado ejecutando:
```bash
curl http://127.0.0.1:8000/api/v1/config
```

> El contenedor usa `network_mode: host`, por lo que alcanza a Ollama directamente en `127.0.0.1:11434`.

---

### 3. Preparar el Capturador de Audio (Host)

El capturador es un script de Python 3 (`audio-capturer/capturer.py`) que lee el monitor de audio del sistema (PipeWire/PulseAudio). El overlay lo invoca solo, pero puedes probarlo manualmente:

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

### 4. Ejecutar la Aplicación Overlay (Frontend)

En otra terminal, navega al frontend, crea el `.env` opcional e instala las dependencias:

```bash
cd speakassist-frontend
cp .env.example .env
npm install
```

**Modo desarrollo** — lanza Vite + la ventana Tauri:

```bash
npm run tauri dev
```

Al pulsar **Iniciar Sesión** dentro de la app, el overlay invocará automáticamente `audio-capturer/capturer.py`.

**Compilar para producción (AppImage):**

```bash
npm run tauri build
```

El instalable se genera en `src-tauri/target/release/bundle/appimage/`.

---

### Resumen del orden de arranque

1. `ollama serve` (y asegurar un modelo descargado)
2. `cd speakassist-backend && podman-compose up --build`
3. `cd speakassist-frontend && npm install && npm run tauri dev`
4. En la app: selecciona idioma y modelo → **Iniciar Sesión**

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
   - Al cambiar a "Yo", la última intervención del entrevistador se procesa como pregunta, generando una respuesta en formato de puntos clave (*Key Points*).
   - Puedes alternar la visibilidad de la ventana en cualquier momento con `Ctrl+Alt+S` o minimizarla a un **Chip Flotante** draggable.

3. **Finalizar y Exportar (Ended View):**
   - Haz clic en **Detener Sesión**.
   - Haz clic en **Exportar Sesión** para generar un archivo Markdown completo en la carpeta `speakassist-backend/exports/`.

---

## ⚙️ Variables de Entorno

### Backend (`speakassist-backend/.env`)

| Variable | Valor por defecto | Descripción |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | URL del servicio Ollama en el host |
| `WHISPER_MODEL_SIZE` | `small` | Tamaño del modelo Whisper (`tiny`, `base`, `small`, `medium`) |
| `PORT` | `8000` | Puerto del servidor FastAPI |
| `LOG_LEVEL` | `INFO` | Nivel de logs (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `EXPORT_DIR` | `/app/exports` | Ruta interna para guardar exports en el contenedor |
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
