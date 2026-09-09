import json
import os

import aiohttp
from aiogram.types import InlineKeyboardMarkup

from app.config import settings
from app.enums import MediaKind

_METHOD_AND_FIELD = {
    MediaKind.photo: ("sendPhoto", "photo"),
    MediaKind.video: ("sendVideo", "video"),
    MediaKind.audio: ("sendAudio", "audio"),
}


async def send_media(
    chat_id: int,
    kind: MediaKind,
    file_path: str,
    caption: str | None = None,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> int:
    """Sends a photo/video/audio file to Bale directly via a raw multipart
    POST, bypassing aiogram's own send_photo/send_video/send_audio. Returns
    the sent message's id, so callers can track/delete it later (e.g. to
    clear an old screen before showing a new one).

    aiogram always uploads files using the Bot API's `attach://<random-key>`
    indirection (the field's string value is `attach://xyz` and the actual
    bytes are a separate multipart part named `xyz`) — real Telegram servers
    resolve that, but Bale's server does not: it tries to fetch the string
    value as an HTTP URL and fails ("failed to get HTTP URL content"),
    confirmed by testing directly against tapi.bale.ai. Sending the file
    under its real field name (e.g. "photo") in a plain multipart request
    works correctly against Bale.

    Separately, Bale's multipart endpoints (sendPhoto/sendVideo/sendAudio)
    silently drop a `reply_markup` field sent alongside the file — the
    response comes back without it and no keyboard appears on the message,
    confirmed by comparing the raw API response with and without it, and
    by trying both a JSON-typed form field and a query-string parameter
    (neither worked). `sendMessage` and `editMessageReplyMarkup`, which are
    plain JSON requests with no file involved, DO attach it correctly. So
    when a keyboard is requested here, the media is sent first without one,
    then a follow-up `editMessageReplyMarkup` call attaches it — confirmed
    working against tapi.bale.ai.
    """
    method, field_name = _METHOD_AND_FIELD[kind]
    base_url = f"{settings.bale_api_base}/bot{settings.bale_bot_token}"

    form = aiohttp.FormData()
    form.add_field("chat_id", str(chat_id))
    if caption:
        form.add_field("caption", caption)

    async with aiohttp.ClientSession() as session:
        with open(file_path, "rb") as f:
            form.add_field(field_name, f, filename=os.path.basename(file_path))
            async with session.post(f"{base_url}/{method}", data=form) as resp:
                text = await resp.text()
                if resp.status != 200:
                    raise RuntimeError(f"Bale API error from {method}: {text}")
                result = json.loads(text)["result"]

        if reply_markup is not None:
            payload = {
                "chat_id": chat_id,
                "message_id": result["message_id"],
                "reply_markup": reply_markup.model_dump(mode="json", exclude_none=True),
            }
            async with session.post(f"{base_url}/editMessageReplyMarkup", json=payload) as resp:
                text = await resp.text()
                if resp.status != 200:
                    raise RuntimeError(f"Bale API error from editMessageReplyMarkup: {text}")

    return result["message_id"]
