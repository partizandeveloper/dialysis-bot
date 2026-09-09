from aiogram import F, Router
from aiogram.types import CallbackQuery

from app.db import async_session
from app.models import BroadcastButton
from bot import texts

router = Router()


@router.callback_query(F.data.startswith("bbtn:"))
async def show_broadcast_button_response(callback: CallbackQuery) -> None:
    """Reveals a broadcast button's feedback text (e.g. "درست بود") as a
    popup rather than a new chat message, so answering a quiz-style
    broadcast doesn't leave a growing trail of messages behind."""
    button_id = int(callback.data.removeprefix("bbtn:"))

    async with async_session() as session:
        button = await session.get(BroadcastButton, button_id)

    if button is None:
        await callback.answer(texts.NOT_FOUND, show_alert=True)
        return

    await callback.answer(button.response_text, show_alert=True)
