"""
Хэш-кэш аудиофайлов.
Ключ: SHA-256(text + voice + speed) → путь к файлу.
TODO: хранить хэши в PostgreSQL, сейчас — in-memory заглушка.
"""

import hashlib
from pathlib import Path

from app.config import get_settings

settings = get_settings()

# В памяти только пока нет БД.
_cache: dict[str, Path] = {}


def make_key(text: str, voice: str | None = None, speed: float | None = None) -> str:
    voice = voice or settings.tts_voice
    speed = speed or settings.tts_speed
    raw = f"{text}|{voice}|{speed}"
    return hashlib.sha256(raw.encode()).hexdigest()


def get(key: str) -> Path | None:
    path = _cache.get(key)
    if path and path.exists():
        return path
    return None


def put(key: str, path: Path) -> None:
    _cache[key] = path
