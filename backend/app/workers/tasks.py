"""
Celery задачи синтеза речи.
"""

import asyncio
import logging
from pathlib import Path
from typing import Literal

from sqlalchemy import update
from sqlalchemy.ext.asyncio import create_async_engine

from app.workers.celery_app import celery_app
from app.config import get_settings
from app.models import Announcement
from app.services import normalizer, tts, hash_cache

logger = logging.getLogger(__name__)
settings = get_settings()


@celery_app.task(name="app.workers.tasks.synthesize_announcement", bind=True, max_retries=3)
def synthesize_announcement(self, ann_id: str, text: str, voice: str, speed: float):
    """Подготовить аудио и сохранить ссылку в объявлении."""
    try:
        normalized = normalizer.normalize(text)
        cache_key = hash_cache.make_key(normalized, voice, speed)

        cached = hash_cache.get(cache_key)
        if cached is not None:
            logger.info("Cache HIT for ann=%s key=%s", ann_id, cache_key[:8])
            out_path = cached
        else:
            out_path = Path(settings.media_dir) / f"{cache_key}.wav"
            tts.synthesize(normalized, out_path)
            hash_cache.put(cache_key, out_path)
            logger.info("Synthesized ann=%s key=%s", ann_id, cache_key[:8])

        audio_url = _to_url(out_path)
        asyncio.run(_save_audio_result(ann_id, "ready", audio_url))
        return {"ann_id": ann_id, "cache_hit": cached is not None, "audio_url": audio_url}

    except Exception as exc:
        logger.error("Synthesis failed for ann=%s: %s", ann_id, exc)
        if self.request.retries >= self.max_retries:
            asyncio.run(_save_audio_result(ann_id, "failed", None))
            raise
        raise self.retry(exc=exc, countdown=5)


async def _save_audio_result(
    ann_id: str, state: Literal["ready", "failed"], audio_url: str | None,
) -> None:
    # Каждый вызов asyncio.run создаёт свой цикл. Закрываем подключение в этом же цикле.
    engine = create_async_engine(settings.database_url)
    try:
        async with engine.begin() as connection:
            statement = update(Announcement).where(Announcement.ann_id == ann_id)
            if state == "failed":
                statement = statement.where(Announcement.audio_state != "ready")
            await connection.execute(statement.values(audio_state=state, audio_url=audio_url))
    finally:
        await engine.dispose()


def _to_url(path: Path) -> str:
    return f"{settings.media_base_url}/{path.name}"
