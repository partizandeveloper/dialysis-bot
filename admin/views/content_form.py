from sqladmin import BaseView, expose
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from starlette.requests import Request
from starlette.responses import RedirectResponse, Response

from app.db import async_session
from app.enums import MediaKind
from app.models import Category, Content, ContentMedia

MEDIA_FIELDS = [
    (MediaKind.photo, "photo", "عکس"),
    (MediaKind.video, "video", "فیلم"),
    (MediaKind.audio, "audio", "فایل صوتی"),
]


def _breadcrumb(category: Category, by_id: dict[int, Category]) -> str:
    """Builds the path from plain Python data instead of `category.parent`,
    so it never needs a relationship that isn't eagerly loaded here."""
    parts = [category.title]
    pid = category.parent_id
    while pid is not None:
        parent = by_id.get(pid)
        if parent is None:
            break
        parts.append(parent.title)
        pid = parent.parent_id
    return " › ".join(reversed(parts))


class ContentFormView(BaseView):
    """One screen to create or edit a training item: its text plus, right
    there, up to one photo/video/audio each — no separate attachments
    section to jump between."""

    name = "افزودن/ویرایش محتوا"
    identity = "content-form"
    icon = "fa-solid fa-plus"

    async def _render(
        self,
        request: Request,
        category_options: list[tuple[int, str]],
        content_id: int | None,
        values: dict,
        existing_files: dict[MediaKind, str],
        error: str | None,
        status_code: int = 200,
    ) -> Response:
        # Everything handed to the template is plain Python data, never a
        # live ORM object: after a failed submit we roll the session back,
        # which expires ORM instances, and touching one from the template
        # would trigger a lazy refresh outside the async context (a 500).
        return await self.templates.TemplateResponse(
            request,
            "content_form.html",
            {
                "category_options": category_options,
                "content_id": content_id,
                "values": values,
                "existing_files": existing_files,
                "media_fields": MEDIA_FIELDS,
                "error": error,
            },
            status_code=status_code,
        )

    @expose("/content-form", methods=["GET", "POST"], identity="content-form")
    async def form(self, request: Request) -> Response:
        content_id_raw = request.query_params.get("id")
        content_id = int(content_id_raw) if content_id_raw else None

        async with async_session() as session:
            categories = list(
                (await session.execute(select(Category).order_by(Category.sort_order))).scalars()
            )
            by_id = {c.id: c for c in categories}
            category_options = [(c.id, _breadcrumb(c, by_id)) for c in categories]

            content: Content | None = None
            existing_media: dict[MediaKind, ContentMedia] = {}
            existing_files: dict[MediaKind, str] = {}
            values = {
                "title": "", "category_id": None, "text_body": "", "sort_order": 0, "is_active": True
            }

            if content_id is not None:
                result = await session.execute(
                    select(Content)
                    .options(selectinload(Content.media))
                    .where(Content.id == content_id)
                )
                content = result.scalar_one_or_none()
                if content is None:
                    return RedirectResponse(
                        request.url_for("admin:list", identity="content"), status_code=303
                    )
                existing_media = {m.kind: m for m in content.media}
                existing_files = {kind: m.file.name for kind, m in existing_media.items()}
                values = {
                    "title": content.title or "",
                    "category_id": content.category_id,
                    "text_body": content.text_body or "",
                    "sort_order": content.sort_order,
                    "is_active": content.is_active,
                }

            if request.method == "GET":
                return await self._render(
                    request, category_options, content_id, values, existing_files, None
                )

            form = await request.form()
            title = (form.get("title") or "").strip() or None
            category_id_raw = form.get("category_id")
            text_body = (form.get("text_body") or "").strip() or None
            sort_order_raw = form.get("sort_order") or "0"
            is_active = form.get("is_active") == "on"

            # Re-render with what the admin actually typed if something fails.
            values = {
                "title": title or "",
                "category_id": int(category_id_raw) if category_id_raw else None,
                "text_body": text_body or "",
                "sort_order": sort_order_raw,
                "is_active": is_active,
            }

            error = None
            if not title:
                error = "عنوان الزامی است."

            category_id = int(category_id_raw) if category_id_raw else None
            if error is None and (category_id is None or category_id not in by_id):
                error = "انتخاب دسته الزامی است."

            try:
                sort_order = int(sort_order_raw)
            except ValueError:
                sort_order = 0
                error = error or "«ترتیب نمایش» باید یک عدد باشد."

            if error is None:
                if content is None:
                    content = Content(category_id=category_id, title=title, text_body=text_body)
                    session.add(content)
                    await session.flush()
                else:
                    content.category_id = category_id
                    content.title = title
                    content.text_body = text_body
                content.sort_order = sort_order
                content.is_active = is_active

                has_media = False
                for kind, field_name, _label in MEDIA_FIELDS:
                    upload = form.get(f"file_{field_name}")
                    remove_flag = form.get(f"remove_{field_name}") == "on"
                    current = existing_media.get(kind)

                    if upload is not None and getattr(upload, "filename", ""):
                        if current is not None:
                            current.file = upload
                        else:
                            session.add(
                                ContentMedia(content_id=content.id, kind=kind, file=upload)
                            )
                        has_media = True
                    elif remove_flag and current is not None:
                        await session.delete(current)
                    elif current is not None:
                        has_media = True

                if not text_body and not has_media:
                    error = "حداقل متن یا یک فایل (عکس/فیلم/صوت) لازم است."

            if error is not None:
                await session.rollback()
                return await self._render(
                    request,
                    category_options,
                    content_id,
                    values,
                    existing_files,
                    error,
                    status_code=400,
                )

            await session.commit()

        return RedirectResponse(request.url_for("admin:list", identity="content"), status_code=303)
