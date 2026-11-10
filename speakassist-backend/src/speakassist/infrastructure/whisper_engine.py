"""Whisper engine.

Contract in docs/backend/INTEGRATIONS.md:

- Engine: ``faster-whisper``, model ``small``, int8 quantization, CPU device,
  compute type ``int8``.
- The model cache lives in a mounted volume; the model downloads on first
  run only.
- Language is derived from the session override. When ``None``, Whisper
  auto-detects from the first segment.
- Chunks are decoded in order. Per-segment output includes ``text``,
  ``start``, and ``end``.
- A transcription failure maps to ``TRANSCRIPTION_ERROR``.

Silence gating:

- Whisper (``small``) hallucinates speech (e.g. repeated "you") on silence.
  Chunks whose RMS energy is below ``SILENCE_RMS_THRESHOLD`` are discarded
  before the model is touched, so monitor silence never produces segments
  and never locks the interview language.

The public interface is ``WhisperEngine`` so tests can inject a fake
(see docs/backend/TESTING.md).
"""

from __future__ import annotations

import io
import logging
import math
import os
import struct
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from speakassist.domain.errors import TranscriptionError
from speakassist.logging.json_formatter import EVENT_INTERNAL_ERROR

logger = logging.getLogger("speakassist.infrastructure.whisper")

# PCM framing contract: 16-bit little-endian, mono, 16 kHz.
SAMPLE_WIDTH = 2
CHANNELS = 1
SAMPLE_RATE = 16000

# Near-silent chunks (RMS below this value, ~-64 dBFS) are skipped so Whisper
# does not hallucinate speech on monitor silence. Speech captured at any
# audible level is far above this threshold.
SILENCE_RMS_THRESHOLD = 20.0


def _cache_root() -> Path:
    """User cache directory for the Whisper model (docs/backend/INTEGRATIONS.md).

    Lives outside the packaged sidecar so the model downloads only on first
    run and survives application upgrades.
    """
    base = os.environ.get("XDG_CACHE_HOME", "").strip()
    root = Path(base).expanduser() if base else Path.home() / ".cache"
    return root / "speakassist" / "whisper"


def _rms(pcm: bytes) -> float:
    """Root-mean-square amplitude of PCM 16-bit LE samples."""
    if not pcm:
        return 0.0
    count = 0
    acc = 0.0
    for sample, in struct.iter_unpack("<h", pcm):
        acc += sample * sample
        count += 1
    if count == 0:
        return 0.0
    return math.sqrt(acc / count)


def _is_silent(pcm: bytes) -> bool:
    """True when the PCM chunk carries no audible content."""
    return _rms(pcm) < SILENCE_RMS_THRESHOLD


@dataclass(frozen=True)
class WhisperSegment:
    """A single transcription segment."""

    text: str
    start: float
    end: float


class WhisperEngine(Protocol):
    """Interface used by the transcription service."""

    def transcribe(self, audio: bytes, language: str | None) -> tuple[list[WhisperSegment], str]:
        """Transcribe raw PCM audio.

        Returns ``(segments, detected_language)``. ``language`` is the session
        override; pass ``None`` to auto-detect.
        """
        ...


def _pcm_to_wav(pcm: bytes) -> bytes:
    """Wrap raw PCM 16-bit mono 16 kHz into an in-memory WAV container."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(CHANNELS)
        wav.setsampwidth(SAMPLE_WIDTH)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(pcm)
    return buffer.getvalue()


class FasterWhisperEngine:
    """faster-whisper implementation loaded lazily on first transcription."""

    def __init__(self, model_size: str = "small") -> None:
        self._model_size = model_size
        self._model = None

    def _load_model(self):
        if self._model is None:
            from faster_whisper import WhisperModel

            download_root = _cache_root()
            download_root.mkdir(parents=True, exist_ok=True)
            self._model = WhisperModel(
                self._model_size,
                device="cpu",
                compute_type="int8",
                download_root=str(download_root),
            )
        return self._model

    def transcribe(self, audio: bytes, language: str | None) -> tuple[list[WhisperSegment], str]:
        if not audio or _is_silent(audio):
            # Silence gate: never feed near-silent chunks to the model.
            return [], ""
        try:
            model = self._load_model()
            segments_iter, info = model.transcribe(
                io.BytesIO(_pcm_to_wav(audio)),
                language=language,
                beam_size=5,
                vad_filter=False,
            )
            segments = [
                WhisperSegment(text=segment.text.strip(), start=float(segment.start), end=float(segment.end))
                for segment in segments_iter
                if segment.text and segment.text.strip()
            ]
            return segments, info.language
        except Exception as exc:  # wrap infrastructure errors
            logger.exception(
                "Whisper transcription failed",
                extra={"event": EVENT_INTERNAL_ERROR, "session_id": None},
            )
            raise TranscriptionError() from exc
