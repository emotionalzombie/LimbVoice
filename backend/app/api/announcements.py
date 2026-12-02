from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.websocket import broadcast_status
from app.config import get_settings
from app.database import get_session
from app.models import Announcement
from app.schemas.announcements import (
    AnnouncementAccepted,
    AnnouncementAudioStatus,
    AnnouncementCreate,
    AnnouncementPlaybackResult,
    AnnouncementPublishResult,
    AnnouncementSendResult,
)
from app.services.mqtt_publisher import publish_play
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


@router.get("/{ann_id}", response_model=AnnouncementAudioStatus)
async def get_announcement(
    ann_id: str,
    session: AsyncSession = Depends(get_session),
) -> AnnouncementAudioStatus:
    """Вернуть состояние подготовки аудио и ссылку для предпрослушивания."""
    announcement = await session.get(Announcement, ann_id)
    if announcement is None:
        raise HTTPException(status_code=404, detail="Объявление не найдено")
    return AnnouncementAudioStatus(
        ann_id=announcement.ann_id,
        audio_state=announcement.audio_state,
        audio_url=announcement.audio_url,
    )


@router.post("/{ann_id}/send", response_model=AnnouncementSendResult)
async def send_announcement(
    ann_id: str,
    session: AsyncSession = Depends(get_session),
) -> AnnouncementSendResult:
    """Опубликовать команду воспроизведения для сохранённых адресатов."""
    announcement = await session.get(Announcement, ann_id)
    if announcement is None:
        raise HTTPException(status_code=404, detail="Объявление не найдено")
    if announcement.audio_state != "ready" or not announcement.audio_url:
        raise HTTPException(status_code=409, detail="Аудио объявления ещё не готово к отправке")

    device_ids = list(dict.fromkeys(announcement.device_ids))
    audio_url = announcement.audio_url
    await session.rollback()
    confirmed = await run_in_threadpool(publish_play, device_ids, ann_id, audio_url)
    return AnnouncementSendResult(
        ann_id=ann_id,
        items=[
            AnnouncementPublishResult(
                device_id=device_id,
                status="published" if device_id in confirmed else "unconfirmed",
            )
            for device_id in device_ids
        ],
    )


@router.post("/{ann_id}/playback", status_code=204)
async def report_playback(
    ann_id: str,
    result: AnnouncementPlaybackResult,
    session: AsyncSession = Depends(get_session),
) -> None:
    """Передать диспетчерам результат воспроизведения от борта."""
    announcement = await session.get(Announcement, ann_id)
    if announcement is None or result.device_id not in announcement.device_ids:
        raise HTTPException(status_code=404, detail="Адресат объявления не найден")
    await session.rollback()
    await broadcast_status({
        "type": "announcement_playback",
        "ann_id": ann_id,
        **result.model_dump(),
    })
