"""
Celery задачи синтеза речи.
"""

import logging
from pathlib import Path

from app.workers.celery_app import celery_app
from app.config import get_settings
from app.services import normalizer, tts, hash_cache

logger = logging.getLogger(__name__)
settings = get_settings()


@celery_app.task(name="app.workers.tasks.synthesize_announcement", bind=True, max_retries=3)
def synthesize_announcement(self, ann_id: str, text: str, voice: str, speed: float):
    """
    1. Нормализовать текст
    2. Проверить хэш-кэш
    3. Синтезировать если нет в кэше
    4. Вернуть audio_url
    TODO: после добавления БД — обновлять статус объявления.
    """
    try:
        normalized = normalizer.normalize(text)
        cache_key = hash_cache.make_key(normalized, voice, speed)

        cached = hash_cache.get(cache_key)
        if cached:
            logger.info("Cache HIT for ann=%s key=%s", ann_id, cache_key[:8])
            return {"ann_id": ann_id, "cache_hit": True, "audio_url": _to_url(cached)}

        out_path = Path(settings.media_dir) / f"{cache_key}.wav"
        tts.synthesize(normalized, out_path)
        hash_cache.put(cache_key, out_path)

        logger.info("Synthesized ann=%s key=%s", ann_id, cache_key[:8])
        return {"ann_id": ann_id, "cache_hit": False, "audio_url": _to_url(out_path)}

    except Exception as exc:
        logger.error("Synthesis failed for ann=%s: %s", ann_id, exc)
        raise self.retry(exc=exc, countdown=5)


def _to_url(path: Path) -> str:
    return f"{settings.media_base_url}/{path.name}"
