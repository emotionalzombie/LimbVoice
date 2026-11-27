from celery import Celery
from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "limbvoice",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Europe/Moscow",
    task_routes={
        "app.workers.tasks.synthesize_announcement": {"queue": "synthesis"},
    },
)
