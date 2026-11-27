from uuid import uuid4

from fastapi import APIRouter, HTTPException, status
from starlette.concurrency import run_in_threadpool

from app.config import get_settings
from app.schemas.announcements import AnnouncementAccepted, AnnouncementCreate
from app.workers.tasks import synthesize_announcement

router = APIRouter(prefix="/announcements", tags=["announcements"])


@router.post(
    "",
    response_model=AnnouncementAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_announcement(body: AnnouncementCreate) -> AnnouncementAccepted:
    """
    Принять объявление и поставить подготовку аудио в очередь.

    Это учебный вертикальный срез: запись объявления и адресатов в БД,
    идемпотентность по client_request_id и получение результата синтеза
    будут добавлены отдельными шагами. Пока device_ids проверяются схемой,
    но ещё не сохраняются и не используются для доставки.
    """
    settings = get_settings()
    ann_id = f"ann_{uuid4().hex}"

    try:
        await run_in_threadpool(
            synthesize_announcement.apply_async,
            args=[ann_id, body.text, settings.tts_voice, settings.tts_speed],
            task_id=ann_id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Сервис подготовки аудио временно недоступен",
        ) from exc

    return AnnouncementAccepted(ann_id=ann_id)


@router.get("/{ann_id}")
async def get_announcement(ann_id: str):
    """
    Статус объявления.
    TODO: запрос к БД.
    """
    raise HTTPException(status_code=501, detail="Not implemented yet")


@router.post("/{ann_id}/send")
async def send_announcement(ann_id: str):
    """
    Второй шаг after_preview: подтвердить и разослать на борта.
    TODO: MQTT publish.
    """
    raise HTTPException(status_code=501, detail="Not implemented yet")
