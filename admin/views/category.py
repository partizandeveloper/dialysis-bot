from sqladmin import ModelView
from sqladmin.filters import BooleanFilter, ForeignKeyFilter

from app.models import Category


class CategoryAdmin(ModelView, model=Category):
    name = "دسته‌بندی"
    name_plural = "دسته‌بندی‌ها"
    icon = "fa-solid fa-sitemap"

    # SQLAdmin has no native drag-and-drop tree widget. The breadcrumb
    # column (full path from the root) plus filtering by parent is a
    # workable Phase-1 substitute for browsing the tree.
    column_list = [Category.id, "breadcrumb", Category.sort_order, Category.is_active]
    column_details_list = [
        Category.id,
        "breadcrumb",
        Category.parent,
        Category.sort_order,
        Category.is_active,
    ]
    column_searchable_list = [Category.title]
    column_sortable_list = [Category.sort_order, Category.title]
    column_filters = [
        ForeignKeyFilter(
            Category.parent_id, Category.title, foreign_model=Category, title="دسته‌ی والد"
        ),
        BooleanFilter(Category.is_active, title="فعال"),
    ]
    column_labels = {
        "breadcrumb": "مسیر کامل",
        Category.title: "عنوان",
        Category.parent: "دسته‌ی والد",
        Category.sort_order: "ترتیب نمایش",
        Category.is_active: "فعال",
    }

    form_columns = [Category.parent, Category.title, Category.sort_order, Category.is_active]
