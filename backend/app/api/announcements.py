from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.websocket import broadcast_status
from app.config import get_settings
from app.database import get_session
from app.models import Announcement, AnnouncementPlayback, AnnouncementSendAttempt
from app.schemas.announcements import (
    AnnouncementAccepted,
    AnnouncementAudioStatus,
    AnnouncementCreate,
    AnnouncementPlaybackResult,
    AnnouncementPlaybackSnapshot,
    AnnouncementPublishResult,
    AnnouncementSendResult,
    AnnouncementRetry,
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
    playback = await session.scalars(
        select(AnnouncementPlayback)
        .where(AnnouncementPlayback.ann_id == ann_id)
        .order_by(AnnouncementPlayback.device_id)
    )
    return AnnouncementAudioStatus(
        ann_id=announcement.ann_id,
        audio_state=announcement.audio_state,
        audio_url=announcement.audio_url,
        playback=[AnnouncementPlaybackSnapshot.model_validate(item) for item in playback],
    )


@router.post("/{ann_id}/send", response_model=AnnouncementSendResult)
async def send_announcement(
    ann_id: str,
    session: AsyncSession = Depends(get_session),
    retry: AnnouncementRetry | None = None,
) -> AnnouncementSendResult:
    """Отправить объявление один раз или явно повторить для одного борта."""
    announcement = await session.scalar(
        select(Announcement).where(Announcement.ann_id == ann_id).with_for_update()
    )
    if announcement is None:
        raise HTTPException(status_code=404, detail="Объявление не найдено")
    if announcement.audio_state != "ready" or not announcement.audio_url:
        raise HTTPException(status_code=409, detail="Аудио объявления ещё не готово к отправке")

    device_ids = list(dict.fromkeys(announcement.device_ids))
    audio_url = announcement.audio_url
    key = "initial"
    if retry is not None:
        if retry.device_id not in device_ids:
            raise HTTPException(status_code=404, detail="Адресат объявления не найден")
        device_ids = [retry.device_id]
        key = str(retry.request_id)

    attempt = await session.scalar(
        select(AnnouncementSendAttempt).where(
            AnnouncementSendAttempt.ann_id == ann_id,
            AnnouncementSendAttempt.request_key == key,
        )
    )
    if attempt is not None:
        if retry is not None and attempt.device_ids != device_ids:
            raise HTTPException(status_code=409, detail="Ключ уже использован для другого борта")
    else:
        attempt = AnnouncementSendAttempt(ann_id=ann_id, request_key=key, device_ids=device_ids)
        session.add(attempt)
        await session.execute(
            delete(AnnouncementPlayback).where(
                AnnouncementPlayback.ann_id == ann_id,
                AnnouncementPlayback.device_id.in_(device_ids),
            )
        )
        await session.commit()
        # Фиксируем попытку до MQTT, чтобы повтор HTTP не запустил воспроизведение снова.
        confirmed = await run_in_threadpool(publish_play, device_ids, ann_id, audio_url, attempt.attempt_id)
        attempt.confirmed = sorted(confirmed)
        await session.commit()

    return AnnouncementSendResult(
        ann_id=ann_id,
        attempt_id=attempt.attempt_id,
        items=[
            AnnouncementPublishResult(
                device_id=device_id,
                status="published" if device_id in (attempt.confirmed or []) else "unconfirmed",
            )
            for device_id in attempt.device_ids
        ],
    )


@router.post("/{ann_id}/playback", status_code=204)
async def report_playback(
    ann_id: str,
    result: AnnouncementPlaybackResult,
    session: AsyncSession = Depends(get_session),
) -> None:
    """Передать диспетчерам результат воспроизведения от борта."""
    announcement = await session.scalar(
        select(Announcement).where(Announcement.ann_id == ann_id).with_for_update()
    )
    if announcement is None or result.device_id not in announcement.device_ids:
        raise HTTPException(status_code=404, detail="Адресат объявления не найден")
    attempts = await session.scalars(
        select(AnnouncementSendAttempt)
        .where(AnnouncementSendAttempt.ann_id == ann_id)
        .order_by(AnnouncementSendAttempt.attempt_id.desc())
    )
    latest = next((attempt for attempt in attempts if result.device_id in attempt.device_ids), None)
    if result.attempt_id != (latest.attempt_id if latest else None):
        # Запоздалый отчёт от предыдущей попытки не меняет текущий результат.
        return
    statement = insert(AnnouncementPlayback).values(
        ann_id=ann_id, device_id=result.device_id, status=result.status, attempt_id=result.attempt_id,
    )
    saved = (await session.scalars(
        statement.on_conflict_do_update(
            index_elements=[AnnouncementPlayback.ann_id, AnnouncementPlayback.device_id],
            set_={
                "status": statement.excluded.status,
                "attempt_id": statement.excluded.attempt_id,
                "reported_at": func.clock_timestamp(),
            },
        ).returning(AnnouncementPlayback)
    )).one()
    snapshot = AnnouncementPlaybackSnapshot.model_validate(saved)
    await session.commit()
    await broadcast_status({
        "type": "announcement_playback",
        "ann_id": ann_id,
        **snapshot.model_dump(mode="json"),
    })
