import asyncio
import logging

from aiogram.exceptions import TelegramForbiddenError
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db import async_session
from app.enums import BroadcastStatus, RecipientStatus
from app.models import BroadcastMessage, BroadcastRecipient, User, utcnow
from bot.client import build_bot
from bot.keyboards import broadcast_buttons_kb
from bot.media import send_media

logger = logging.getLogger(__name__)

# Bale doesn't publish precise outbound rate limits, so this pacing is a
# conservative, tunable guess rather than a guarantee.
SEND_DELAY_SECONDS = 0.3


async def _send_one(bot, chat_id: int, message: BroadcastMessage) -> None:
    """A broadcast is optional text plus, optionally, one photo/video/audio
    each, same combinable-parts idea as `Content` (see
    `navigation._send_content`) — sent as one or more messages, with any
    buttons attached to the last part only."""
    kb = broadcast_buttons_kb(message.buttons)

    parts: list[tuple[str, str | None]] = []
    if message.text_body:
        parts.append(("text", message.text_body))
    for media in message.media:
        parts.append((media.kind, media))

    for index, (kind, payload) in enumerate(parts):
        is_last = index == len(parts) - 1
        markup = kb if is_last else None
        if kind == "text":
            await bot.send_message(chat_id, payload, reply_markup=markup)
        else:
            # aiogram's own send_photo/send_video/send_audio use the Bot
            # API's attach:// indirection for uploads, which Bale's server
            # doesn't resolve (see bot/media.py) — send_media() does a plain
            # multipart upload instead, which Bale actually accepts.
            await send_media(
                chat_id, kind, payload.file.path, caption=payload.caption, reply_markup=markup
            )


def _looks_like_blocked(exc: Exception) -> bool:
    return isinstance(exc, TelegramForbiddenError) or "block" in str(exc).lower()


async def send_broadcast(broadcast_id: int) -> None:
    """Runs as a fire-and-forget asyncio task from the admin process (a
    plain aiogram Bot used only to call send_* methods here — a separate
    object from the bot process's long-polling Dispatcher; they share
    nothing but the bot token and the database).

    Known Phase-1 limitation: this task has no persistence — if the admin
    process restarts mid-send, sending stops with whatever was already
    marked `sent`/`failed`. Acceptable at Phase-1 volume; a real task queue
    would be the fix if broadcast usage grows.
    """
    bot = build_bot()
    try:
        async with async_session() as session:
            message = await session.scalar(
                select(BroadcastMessage)
                .options(
                    selectinload(BroadcastMessage.media), selectinload(BroadcastMessage.buttons)
                )
                .where(BroadcastMessage.id == broadcast_id)
            )
            if message is None:
                return

            pending = (
                (
                    await session.execute(
                        select(BroadcastRecipient, User)
                        .join(User, BroadcastRecipient.user_id == User.id)
                        .where(
                            BroadcastRecipient.broadcast_id == broadcast_id,
                            BroadcastRecipient.status == RecipientStatus.pending,
                        )
                    )
                )
                .all()
            )

            for recipient, user in pending:
                try:
                    await _send_one(bot, user.bale_user_id, message)
                    recipient.status = RecipientStatus.sent
                    recipient.sent_at = utcnow()
                    message.sent_count += 1
                except Exception as exc:  # noqa: BLE001 - log & continue, one bad recipient shouldn't kill the run
                    recipient.status = RecipientStatus.failed
                    recipient.error_message = str(exc)[:500]
                    message.failed_count += 1
                    if _looks_like_blocked(exc):
                        user.is_blocked = True
                    logger.warning(
                        "Broadcast %s: failed to send to user %s: %s", broadcast_id, user.id, exc
                    )

                await session.commit()
                await asyncio.sleep(SEND_DELAY_SECONDS)

            message.status = (
                BroadcastStatus.failed
                if message.total_recipients > 0 and message.sent_count == 0
                else BroadcastStatus.completed
            )
            await session.commit()
    finally:
        await bot.session.close()
