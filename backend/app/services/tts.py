"""
TTS-бэкенд.
Сейчас: mock — генерирует WAV с синусоидой пропорционально длине текста.
Позже: заменить на Silero или Qwen3-TTS без изменения интерфейса.
"""

import math
import struct
import wave
from pathlib import Path

from app.config import get_settings

settings = get_settings()


def synthesize(text: str, out_path: Path) -> Path:
    backend = settings.tts_backend
    if backend == "mock":
        return _mock_synth(text, out_path)
    raise NotImplementedError(f"TTS backend '{backend}' not implemented yet")


def _mock_synth(text: str, out_path: Path) -> Path:
    """
    Генерирует WAV: короткий сигнальный тон (440 Гц) +
    тишина пропорционально числу слов (имитация длительности речи).
    """
    sample_rate = 22050
    word_count = max(1, len(text.split()))
    # ~0.3с на слово + 0.5с тон в начале
    duration_s = 0.5 + word_count * 0.3
    n_samples = int(sample_rate * duration_s)

    out_path.parent.mkdir(parents=True, exist_ok=True)

    with wave.open(str(out_path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)   # 16-bit
        wf.setframerate(sample_rate)

        frames = bytearray()
        for i in range(n_samples):
            t = i / sample_rate
            if t < 0.5:
                # тон 440 Гц
                sample = int(16000 * math.sin(2 * math.pi * 440 * t))
            else:
                # тишина (имитация речи)
                sample = 0
            frames += struct.pack("<h", sample)
        wf.writeframes(bytes(frames))

    return out_path
