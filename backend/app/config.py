from functools import lru_cache
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # App
    app_name: str = "LimbVoice API"
    app_version: str = "0.1.0"
    api_prefix: str = "/api/v1"
    debug: bool = False
    secret_key: str = "dev-secret-change-in-production"

    # Database
    database_url: str = "postgresql+asyncpg://limbvoice:limbvoice@localhost:5432/limbvoice"

    # Redis / Celery
    redis_url: str = "redis://localhost:6379/0"

    # MQTT
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883

    # Media storage
    media_dir: str = "/app/media"
    media_base_url: str = "http://localhost:8000/media"

    # TTS
    tts_backend: Literal["mock", "silero", "qwen3"] = "mock"
    tts_voice: str = "sevastopol_v1"
    tts_speed: float = 1.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
