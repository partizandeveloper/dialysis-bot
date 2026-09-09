from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer

from app.config import settings


def build_bot() -> Bot:
    """Build an aiogram Bot pointed at Bale's API instead of Telegram's.
    Bale's Bot API (tapi.bale.ai) is a documented near-clone of Telegram's
    Bot API, so aiogram works against it once the base URL is overridden."""
    session = AiohttpSession(api=TelegramAPIServer.from_base(settings.bale_api_base))
    return Bot(token=settings.bale_bot_token, session=session)
