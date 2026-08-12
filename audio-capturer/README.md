# Audio Capturer — SpeakAssist

Componente nativo del host que captura el **monitor de audio del sistema**
(PipeWire/PulseAudio) y lo transmite al backend por WebSocket en frames
PCM 16-bit little-endian, mono, 16 kHz, con un máximo de 4096 bytes por frame
(contrato en `docs/backend/INTEGRATIONS.md`).

Sin este componente el backend nunca recibe audio y, por tanto, no se genera
ninguna transcripción.

## Requisitos

- Python ≥ 3.8 (solo biblioteca estándar, sin dependencias).
- `parec` (paquete `pulseaudio-utils`) **o** `pw-record` (paquete
  `pipewire-tools`). `parec` se usa por defecto; `pw-record` es el fallback.

## Uso

```bash
python3 audio-capturer/capturer.py --session <session_id>
```

El capturador conecta con `WS /api/v1/sessions/{session_id}/audio` del backend,
espera el primer mensaje (`audio_ws_connected`) y comienza a enviar frames
mientras haya audio. Cuando el backend cierra la conexión (sesión detenida) o
recibe `SIGTERM`, termina limpiamente.

## Configuración

| Variable | Descripción | Por defecto |
|----------|-------------|-------------|
| `SPEAKASSIST_BACKEND_URL` | URL base del backend | `http://127.0.0.1:8000` |
| `SPEAKASSIST_AUDIO_DEVICE` | Fuente/monitor PulseAudio | `@DEFAULT_MONITOR@` |

## Integración con el overlay

En `speakassist-frontend`, el comando Tauri `start_audio_capture` lanza este
script automáticamente al pulsar "Iniciar sesión" (y `stop_audio_capture` al
detener). Ejecutable Python configurable con la variable `SPEAKASSIST_PYTHON`.

## Notas

- Solo Linux (MVP). `select()` no está disponible en Windows.
- El monitor entrega silencio cuando no se reproduce audio: la transcripción
  solo avanza cuando hay audio real (p. ej. la llamada de la entrevista).
- En producción, el script se empaqueta con el binario Tauri vía
  `bundle.resources` (ver `tauri.conf.json`).
