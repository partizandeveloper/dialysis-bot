from aiogram import Router

from bot.handlers.broadcast import router as broadcast_router
from bot.handlers.navigation import router as navigation_router
from bot.handlers.start import router as start_router

router = Router()
router.include_router(start_router)
router.include_router(navigation_router)
router.include_router(broadcast_router)
