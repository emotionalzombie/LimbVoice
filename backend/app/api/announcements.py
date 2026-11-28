from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.config import get_settings
from app.database import get_session
from app.models import Announcement
from app.schemas.announcements import AnnouncementAccepted, AnnouncementCreate
from app.workers.tasks import synthesize_announcement

router = APIRouter(prefix="/announcements", tags=["announcements"])


@router.post(
    "",
    response_model=AnnouncementAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_announcement(
    body: AnnouncementCreate,
    session: AsyncSession = Depends(get_session),
) -> AnnouncementAccepted:
    """Сохранить объявление и поставить его аудио на подготовку."""
    device_ids = sorted(set(body.device_ids))
    async with session.begin():
        await session.execute(
            insert(Announcement)
            .values(
                ann_id=f"ann_{uuid4().hex}",
                client_request_id=body.client_request_id,
                text=body.text,
                device_ids=device_ids,
            )
            .on_conflict_do_nothing(index_elements=[Announcement.client_request_id])
        )

    # Запись уже доступна воркеру. Блокировка сериализует повторы одного запроса.
    publish_error = None
    accepted: AnnouncementAccepted | None = None
    async with session.begin():
        announcement = (await session.scalars(
            select(Announcement)
            .where(Announcement.client_request_id == body.client_request_id)
            .with_for_update()
        )).one()
        if announcement.text != body.text or set(announcement.device_ids) != set(device_ids):
            raise HTTPException(status_code=409, detail="Для этого ключа уже принят другой запрос")

        if not announcement.synthesis_enqueued:
            settings = get_settings()
            try:
                await run_in_threadpool(
                    synthesize_announcement.apply_async,
                    args=[announcement.ann_id, announcement.text, settings.tts_voice, settings.tts_speed],
                    task_id=announcement.ann_id,
                )
            except Exception as exc:
                announcement.audio_state = "failed"
                publish_error = exc
            else:
                announcement.synthesis_enqueued = True
                announcement.audio_state = "preparing"
        accepted = AnnouncementAccepted(ann_id=announcement.ann_id)

    if publish_error is not None:
        raise HTTPException(status_code=503, detail="Очередь подготовки аудио недоступна") from publish_error
    if accepted is None:
        raise RuntimeError("Транзакция завершилась без результата создания объявления")
    return accepted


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
