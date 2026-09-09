from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.models import BroadcastButton, Category, Content
from bot import texts

FOLDER_ICON = "📁"
ITEM_ICON = "📄"


def _nav_rows(back_target: str) -> list[list[InlineKeyboardButton]]:
    """Back (one step up) and Home (straight to the trainings root list),
    each on its own row — a shared row splits the message width between
    the two buttons, and Bale then truncates the Persian labels mid-word.
    A button alone on its row gets the full width and always renders in
    full, emoji included."""
    return [
        [InlineKeyboardButton(text=texts.BACK_BUTTON, callback_data=f"cat:{back_target}")],
        [InlineKeyboardButton(text=texts.HOME_BUTTON, callback_data="cat:root")],
    ]


def category_kb(
    categories: list[Category], back_target: str, show_nav: bool = True
) -> InlineKeyboardMarkup:
    """`show_nav=False` for the trainings root list itself: there's nowhere
    to go "back" to from there, and "home" would just point at the same
    screen, so both buttons would be redundant."""
    builder = InlineKeyboardBuilder()
    for category in categories:
        builder.button(text=f"{FOLDER_ICON} {category.title}", callback_data=f"cat:{category.id}")
    builder.adjust(1)
    if show_nav:
        for row in _nav_rows(back_target):
            builder.row(*row)
    return builder.as_markup()


def content_list_kb(contents: list[Content], back_target: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for item in contents:
        builder.button(text=f"{ITEM_ICON} {item.summary}", callback_data=f"content:{item.id}")
    builder.adjust(1)
    for row in _nav_rows(back_target):
        builder.row(*row)
    return builder.as_markup()


def back_only_kb(back_target: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for row in _nav_rows(back_target):
        builder.row(*row)
    return builder.as_markup()


def broadcast_buttons_kb(buttons: list[BroadcastButton]) -> InlineKeyboardMarkup | None:
    """One button per row — same reasoning as `_nav_rows`: a shared row
    splits the message width and Bale truncates the label mid-word."""
    if not buttons:
        return None
    builder = InlineKeyboardBuilder()
    for button in buttons:
        builder.button(text=button.label, callback_data=f"bbtn:{button.id}")
    builder.adjust(1)
    return builder.as_markup()
