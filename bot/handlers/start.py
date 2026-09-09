from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from sqlalchemy import select

from app.db import async_session
from app.models import User, utcnow
from bot import texts
from bot.handlers.navigation import render_category

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    async with async_session() as session:
        result = await session.execute(
            select(User).where(User.bale_user_id == message.from_user.id)
        )
        user = result.scalar_one_or_none()
        if user is None:
            user = User(bale_user_id=message.from_user.id)
            session.add(user)

        user.first_name = message.from_user.first_name
        user.last_name = message.from_user.last_name
        user.username = message.from_user.username
        user.last_seen_at = utcnow()
        await session.commit()

    # /start goes straight to the trainings root list (with a greeting
    # above it) rather than a bare "press this button" screen.
    await render_category(message.bot, message.chat.id, None, greeting=texts.GREETING)
