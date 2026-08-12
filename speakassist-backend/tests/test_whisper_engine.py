"""Unit tests for the Whisper engine helpers."""

from __future__ import annotations

import io
import struct
import wave

from speakassist.infrastructure.whisper_engine import (
    SILENCE_RMS_THRESHOLD,
    FasterWhisperEngine,
    _is_silent,
    _pcm_to_wav,
    _rms,
)


def test_pcm_to_wav_wraps_frame_with_documented_format():
    pcm = b"\x00\x00" * 1600  # 100 ms of silence at 16 kHz mono 16-bit
    wav_bytes = _pcm_to_wav(pcm)
    with wave.open(io.BytesIO(wav_bytes), "rb") as wav:
        assert wav.getnchannels() == 1
        assert wav.getsampwidth() == 2
        assert wav.getframerate() == 16000
        assert wav.readframes(wav.getnframes()) == pcm


def test_rms_of_silence_is_zero():
    assert _rms(b"\x00\x00" * 8000) == 0.0
    assert _rms(b"") == 0.0


def test_rms_of_constant_amplitude():
    # A square wave of amplitude 1000 has RMS exactly 1000.
    pcm = struct.pack("<2000h", *([1000] * 2000))
    assert abs(_rms(pcm) - 1000.0) < 1e-6


def test_silence_detection_threshold():
    assert _is_silent(b"\x00\x00" * 8000) is True
    quiet = struct.pack("<2000h", *([int(SILENCE_RMS_THRESHOLD)] * 2000))
    assert _is_silent(quiet) is False  # at the threshold it is kept


def test_transcribe_skips_silence_without_loading_the_model():
    """Digital silence is dropped before the model is ever touched."""
    engine = FasterWhisperEngine("small")
    segments, language = engine.transcribe(b"\x00\x00" * 32000, None)
    assert segments == []
    assert language == ""


def test_transcribe_feeds_audible_audio_to_the_model():
    """Chunks above the silence threshold still reach the model."""
    engine = FasterWhisperEngine("small")

    class StubModel:
        def transcribe(self, audio, language=None, beam_size=None, vad_filter=None):
            return iter([type("S", (), {"text": "Hello.", "start": 0.0, "end": 1.0})()]), type(
                "I", (), {"language": "en"}
            )()

    engine._load_model = lambda: StubModel()  # type: ignore[method-assign]
    audible = struct.pack("<32000h", *([1000] * 32000))
    segments, language = engine.transcribe(audible, None)
    assert [s.text for s in segments] == ["Hello."]
    assert language == "en"
