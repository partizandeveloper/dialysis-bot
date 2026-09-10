import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db import async_session
from app.enums import MediaKind
from app.models import Category, Content
from bot import screen_state, texts
from bot.keyboards import back_only_kb, category_kb, content_list_kb
from bot.media import send_media

router = Router()
logger = logging.getLogger(__name__)


def _parse_target(raw: str) -> int | None:
    return None if raw == "root" else int(raw)


async def _clear_screen(bot, chat_id: int) -> None:
    for message_id in screen_state.get(chat_id):
        try:
            await bot.delete_message(chat_id, message_id)
        except Exception:
            logger.debug("Could not delete old screen message %s", message_id, exc_info=True)


async def _show(bot, chat_id: int, text: str, kb=None) -> None:
    """Replaces the chat's current screen with a single text message.
    Bale can't turn a photo/video/audio message into text (or vice versa)
    via editing, so rather than trying to edit and sometimes failing, this
    always deletes whatever the previous screen was made of and sends the
    new one fresh — the chat only ever shows one current screen, never a
    growing trail of old category/content messages."""
    await _clear_screen(bot, chat_id)
    try:
        msg = await bot.send_message(chat_id, text, reply_markup=kb)
        screen_state.set_screen(chat_id, [msg.message_id])
    except Exception:
        logger.exception("Failed to send new screen")


async def _send_content(bot, chat_id: int, content: Content, back_target: str) -> None:
    """A Content item is optional text plus, optionally, one photo/video/
    audio file each, sent as one or more fresh messages (replacing the
    previous screen first, same as _show). The back/home buttons are
    attached only to the last part, but every message sent here is tracked
    so the *whole* item — not just its last message — gets cleared the next
    time the screen changes."""
    kb = back_only_kb(back_target)

    parts: list[tuple[str, str | None]] = []
    if content.text_body:
        parts.append(("text", content.text_body))
    for media in content.media:
        parts.append((media.kind, media))

    await _clear_screen(bot, chat_id)

    if not parts:
        try:
            msg = await bot.send_message(chat_id, texts.EMPTY_CATEGORY, reply_markup=kb)
            screen_state.set_screen(chat_id, [msg.message_id])
        except Exception:
            logger.exception("Failed to send empty-content message")
        return

    sent_ids: list[int] = []
    kb_delivered = False
    for index, (kind, payload) in enumerate(parts):
        is_last = index == len(parts) - 1
        markup = kb if is_last else None
        try:
            if kind == "text":
                msg = await bot.send_message(chat_id, payload, reply_markup=markup)
                sent_ids.append(msg.message_id)
            elif kind in (MediaKind.photo, MediaKind.video, MediaKind.audio):
                message_id = await send_media(
                    chat_id, kind, payload.file.path, caption=payload.caption, reply_markup=markup
                )
                sent_ids.append(message_id)
            if is_last:
                kb_delivered = True
        except Exception:
            logger.exception("Failed to send a content part (kind=%s)", kind)

    if not kb_delivered:
        # A part failed to send (most likely the last one, which was
        # carrying the back/home buttons) — the user must never be left
        # with no way to navigate, so make sure those buttons land somehow.
        try:
            msg = await bot.send_message(chat_id, texts.SEND_ERROR, reply_markup=kb)
            sent_ids.append(msg.message_id)
        except Exception:
            logger.exception("Failed to send the navigation-recovery message too")

    screen_state.set_screen(chat_id, sent_ids)


async def render_category(
    bot, chat_id: int, category_id: int | None, greeting: str | None = None
) -> None:
    """Renders a category screen (its subcategories, or its content if it's
    a leaf). `category_id=None` means the trainings root list — used both
    by the "خانه" nav button and, with `greeting` set, by /start itself, so
    /start goes straight to a full list instead of a bare "press this
    button" screen."""
    async with async_session() as session:
        category: Category | None = None
        if category_id is not None:
            result = await session.execute(
                select(Category)
                .options(selectinload(Category.parent))
                .where(Category.id == category_id, Category.is_active.is_(True))
            )
            category = result.scalar_one_or_none()
            if category is None:
                await _show(bot, chat_id, texts.NOT_FOUND)
                return

        parent_target = (
            "root" if category is None or category.parent_id is None else str(category.parent_id)
        )

        children = list(
            (
                await session.execute(
                    select(Category)
                    .where(Category.parent_id == category_id, Category.is_active.is_(True))
                    .order_by(Category.sort_order)
                )
            ).scalars()
        )

        contents: list[Content] = []
        if category_id is not None:
            contents = list(
                (
                    await session.execute(
                        select(Content)
                        .options(selectinload(Content.media))
                        .where(Content.category_id == category_id, Content.is_active.is_(True))
                        .order_by(Content.sort_order)
                    )
                ).scalars()
            )

        if category is not None:
            title = category.title
        else:
            title = f"{greeting}\n\n{texts.ROOT_LIST_TITLE}" if greeting else texts.ROOT_LIST_TITLE

        is_root = category_id is None

        if children:
            kb = category_kb(children, parent_target, show_nav=not is_root)
            await _show(bot, chat_id, title, kb)
        elif len(contents) == 1:
            # A leaf with exactly one item: skip the extra list screen and
            # show it directly. "Back" goes up to this category's own
            # parent, since there was never an intermediate list screen.
            await _send_content(bot, chat_id, contents[0], back_target=parent_target)
        elif contents:
            await _show(bot, chat_id, title, content_list_kb(contents, parent_target))
        elif is_root:
            # Nothing to browse yet, and no "back"/"home" makes sense here
            # either — this already is home.
            empty_text = f"{greeting}\n\n{texts.EMPTY_ROOT}" if greeting else texts.EMPTY_ROOT
            await _show(bot, chat_id, empty_text)
        else:
            await _show(bot, chat_id, texts.EMPTY_CATEGORY, back_only_kb(parent_target))


@router.callback_query(F.data.startswith("cat:"))
async def show_category(callback: CallbackQuery) -> None:
    category_id = _parse_target(callback.data.removeprefix("cat:"))
    await render_category(callback.bot, callback.message.chat.id, category_id)
    await callback.answer()


@router.callback_query(F.data.startswith("content:"))
async def send_content(callback: CallbackQuery) -> None:
    content_id = int(callback.data.removeprefix("content:"))

    async with async_session() as session:
        result = await session.execute(
            select(Content)
            .options(selectinload(Content.media))
            .where(Content.id == content_id, Content.is_active.is_(True))
        )
        content = result.scalar_one_or_none()
        if content is None:
            await callback.answer(texts.NOT_FOUND, show_alert=True)
            return

        # "Back" here returns to this item's own category, i.e. the list it
        # was picked from.
        await _send_content(
            callback.bot, callback.message.chat.id, content, back_target=str(content.category_id)
        )

    await callback.answer()
