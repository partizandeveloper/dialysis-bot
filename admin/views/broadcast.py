import asyncio

from sqladmin import BaseView, ModelView, expose
from sqlalchemy import select
from starlette.requests import Request
from starlette.responses import RedirectResponse, Response

from app.db import async_session
from app.enums import BroadcastTarget, BroadcastStatus, MediaKind
from app.models import BroadcastButton, BroadcastMedia, BroadcastMessage, BroadcastRecipient, User

MEDIA_FIELDS = [
    (MediaKind.photo, "photo", "عکس"),
    (MediaKind.video, "video", "فیلم"),
    (MediaKind.audio, "audio", "فایل صوتی"),
]


class BroadcastMessageAdmin(ModelView, model=BroadcastMessage):
    name = "پیام همگانی"
    name_plural = "تاریخچه‌ی پیام‌های همگانی"
    icon = "fa-solid fa-bullhorn"

    # History/monitoring only — composing happens on the custom
    # BroadcastComposeView page below, which needs the recipient-picker and
    # button-builder UI that a plain auto-generated create form can't
    # provide.
    can_create = False
    can_edit = False
    can_delete = True

    column_list = [
        BroadcastMessage.id,
        "summary",
        BroadcastMessage.target,
        BroadcastMessage.status,
        BroadcastMessage.total_recipients,
        BroadcastMessage.sent_count,
        BroadcastMessage.failed_count,
        BroadcastMessage.created_at,
    ]
    column_sortable_list = [BroadcastMessage.created_at]
    column_labels = {
        "summary": "خلاصه",
        BroadcastMessage.target: "مخاطبان",
        BroadcastMessage.status: "وضعیت",
        BroadcastMessage.total_recipients: "تعداد کل",
        BroadcastMessage.sent_count: "ارسال‌شده",
        BroadcastMessage.failed_count: "ناموفق",
        BroadcastMessage.created_at: "زمان ایجاد",
    }


class BroadcastComposeView(BaseView):
    """One screen to compose a broadcast: optional text plus, right there,
    up to one photo/video/audio each, plus any number of buttons — each
    with its own feedback text shown as a popup when tapped."""

    name = "ارسال پیام همگانی"
    identity = "broadcast-compose"
    icon = "fa-solid fa-paper-plane"

    async def _render(
        self, request: Request, users: list[User], values: dict, error: str | None, status_code: int = 200
    ) -> Response:
        return await self.templates.TemplateResponse(
            request,
            "broadcast_compose.html",
            {"users": users, "values": values, "error": error},
            status_code=status_code,
        )

    @expose("/broadcast/compose", methods=["GET", "POST"], identity="broadcast-compose")
    async def compose(self, request: Request) -> Response:
        # Imported lazily to avoid a circular import (broadcast_service
        # doesn't need to know about the admin views).
        from admin.broadcast_service import send_broadcast

        default_values = {
            "text_body": "",
            "target": BroadcastTarget.all.value,
            "buttons": [{"label": "", "response_text": ""}],
        }

        async with async_session() as session:
            users = list(
                (
                    await session.execute(
                        select(User)
                        .where(User.is_blocked.is_(False))
                        .order_by(User.joined_at.desc())
                    )
                ).scalars()
            )

            if request.method == "GET":
                return await self._render(request, users, default_values, None)

            form = await request.form()
            text_body = (form.get("text_body") or "").strip() or None
            selected_user_ids = {int(uid) for uid in form.getlist("user_ids") if uid}
            target_raw = form.get("target")

            button_labels = form.getlist("button_label")
            button_responses = form.getlist("button_response")
            buttons_input = [
                {"label": label.strip(), "response_text": response.strip()}
                for label, response in zip(button_labels, button_responses)
            ]

            values = {
                "text_body": text_body or "",
                "target": target_raw,
                "buttons": buttons_input or default_values["buttons"],
            }

            error = None
            if target_raw not in (BroadcastTarget.all.value, BroadcastTarget.subset.value):
                error = "مخاطب پیام مشخص نشده است."

            if error is None and target_raw == BroadcastTarget.subset.value and not selected_user_ids:
                error = "برای ارسال به «برخی از اعضا» باید حداقل یک کاربر انتخاب شود."

            buttons_to_create: list[tuple[str, str]] = []
            if error is None:
                for item in buttons_input:
                    label, response_text = item["label"], item["response_text"]
                    if not label and not response_text:
                        continue
                    if not label or not response_text:
                        error = "برای هر دکمه باید هم متن دکمه و هم متن پاسخ پر شود."
                        break
                    buttons_to_create.append((label, response_text))

            message: BroadcastMessage | None = None
            has_media = False
            if error is None:
                message = BroadcastMessage(text_body=text_body, target=BroadcastTarget(target_raw))
                session.add(message)
                await session.flush()

                for kind, field_name, _label in MEDIA_FIELDS:
                    upload = form.get(f"file_{field_name}")
                    if upload is not None and getattr(upload, "filename", ""):
                        caption = (form.get(f"caption_{field_name}") or "").strip() or None
                        session.add(
                            BroadcastMedia(
                                broadcast_id=message.id, kind=kind, file=upload, caption=caption
                            )
                        )
                        has_media = True

                if not text_body and not has_media:
                    error = "حداقل متن یا یک فایل (عکس/فیلم/صوت) لازم است."

            if error is not None or message is None:
                if message is not None:
                    await session.rollback()
                return await self._render(request, users, values, error, status_code=400)

            for sort_order, (label, response_text) in enumerate(buttons_to_create):
                session.add(
                    BroadcastButton(
                        broadcast_id=message.id,
                        label=label,
                        response_text=response_text,
                        sort_order=sort_order,
                    )
                )

            recipients = (
                users if target_raw == BroadcastTarget.all.value
                else [u for u in users if u.id in selected_user_ids]
            )
            # Insert recipient rows directly (rather than
            # `message.recipients.append(...)`) so we never touch the
            # `recipients` collection attribute — accessing it here would
            # trigger a lazy-load SELECT, which fails outside the request's
            # async context the same way an unloaded relationship did
            # earlier in `Content.summary`.
            session.add_all(
                BroadcastRecipient(broadcast_id=message.id, user_id=user.id)
                for user in recipients
            )

            message.total_recipients = len(recipients)
            message.status = BroadcastStatus.sending
            await session.commit()
            broadcast_id = message.id

        asyncio.create_task(send_broadcast(broadcast_id))

        return RedirectResponse(
            request.url_for("admin:list", identity=BroadcastMessageAdmin.identity),
            status_code=303,
        )
