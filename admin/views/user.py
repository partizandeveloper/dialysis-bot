from sqladmin import ModelView
from sqladmin.filters import BooleanFilter

from app.models import User


class UserAdmin(ModelView, model=User):
    name = "کاربر"
    name_plural = "کاربران"
    icon = "fa-solid fa-user"

    # Users are created automatically by /start, not created manually here.
    can_create = False
    can_edit = True
    can_delete = True

    column_list = [
        User.id,
        User.first_name,
        User.last_name,
        User.username,
        User.joined_at,
        User.is_blocked,
    ]
    column_searchable_list = [User.username, User.first_name, User.last_name]
    column_sortable_list = [User.joined_at]
    column_filters = [BooleanFilter(User.is_blocked, title="مسدود")]
    column_labels = {
        User.first_name: "نام",
        User.last_name: "نام خانوادگی",
        User.username: "یوزرنیم",
        User.joined_at: "تاریخ عضویت",
        User.is_blocked: "مسدود",
    }

    # Only editable field is the block toggle.
    form_columns = [User.is_blocked]
