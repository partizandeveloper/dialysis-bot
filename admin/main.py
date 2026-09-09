from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqladmin import Admin

from admin.auth import AdminAuth
from admin.views.broadcast import BroadcastComposeView, BroadcastMessageAdmin
from admin.views.category import CategoryAdmin
from admin.views.content import ContentAdmin
from admin.views.content_form import ContentFormView
from admin.views.user import UserAdmin
from app.config import settings
from app.db import engine

app = FastAPI(title="پنل مدیریت ربات آموزش دیالیز")

settings.media_root.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=str(settings.media_root)), name="media")

admin = Admin(
    app,
    engine,
    title="پنل مدیریت ربات دیالیز",
    templates_dir="admin/templates",
    authentication_backend=AdminAuth(secret_key=settings.secret_key),
)

admin.add_view(CategoryAdmin)
admin.add_view(ContentFormView)
admin.add_view(ContentAdmin)
admin.add_view(UserAdmin)
admin.add_view(BroadcastMessageAdmin)
admin.add_view(BroadcastComposeView)
