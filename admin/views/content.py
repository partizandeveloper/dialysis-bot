from markupsafe import Markup
from sqladmin import ModelView
from sqladmin.filters import ForeignKeyFilter

from app.models import Category, Content


def _edit_link(model: Content, attribute) -> Markup:
    return Markup(f'<a href="/admin/content-form?id={model.id}">ویرایش</a>')


class ContentAdmin(ModelView, model=Content):
    name = "محتوا"
    name_plural = "محتواها"
    icon = "fa-solid fa-file-lines"

    # Creating/editing happens on the single-screen "افزودن/ویرایش محتوا"
    # custom form (text + optional photo/video/audio together) — this view
    # is just for browsing, searching and deleting.
    can_create = False
    can_edit = False

    column_list = [Content.id, "category_breadcrumb", "summary", "media_count", Content.is_active, "edit_link"]
    column_details_list = [
        Content.id,
        Content.category,
        Content.text_body,
        "media_count",
        Content.sort_order,
        Content.is_active,
    ]
    column_searchable_list = [Content.text_body]
    column_sortable_list = [Content.sort_order]
    column_filters = [
        ForeignKeyFilter(Content.category_id, Category.title, foreign_model=Category, title="دسته"),
    ]
    column_formatters = {"edit_link": _edit_link}
    column_labels = {
        "category_breadcrumb": "دسته",
        "summary": "خلاصه",
        "media_count": "تعداد پیوست",
        "edit_link": "",
        Content.category: "دسته",
        Content.text_body: "متن (اختیاری)",
        Content.sort_order: "ترتیب نمایش",
        Content.is_active: "فعال",
    }
