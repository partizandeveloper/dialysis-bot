"""Tracks which message(s) currently make up each chat's "screen".

Bale (like Telegram) can't turn a text message into a photo or vice versa,
so moving between screens of different types can't always be a clean
in-place edit. To avoid leaving old category/content messages behind as
clutter, every screen transition deletes whatever the chat's previous
screen was made of, then sends the new one fresh.

Purely in-memory and per-process: this is ephemeral UI bookkeeping (which
message ids are currently "the screen"), not real data, so it doesn't need
to survive a bot restart — worst case after a restart is one stray leftover
message on the next transition, not a data problem.
"""

_current: dict[int, list[int]] = {}


def get(chat_id: int) -> list[int]:
    return _current.get(chat_id, [])


def set_screen(chat_id: int, message_ids: list[int]) -> None:
    _current[chat_id] = message_ids
