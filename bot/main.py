import asyncio
import logging

from aiogram import Dispatcher

from bot.client import build_bot
from bot.handlers import router


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    bot = build_bot()
    dp = Dispatcher()
    dp.include_router(router)

    logging.info("Starting long-polling against Bale...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
