from fastapi_storages import FileSystemStorage

from app.config import settings


class SafeFileSystemStorage(FileSystemStorage):
    """FileSystemStorage overwrites a same-named file by default, which would
    silently corrupt whichever DB row pointed at the earlier file (very
    plausible when uploads come from phone camera rolls, e.g. many
    `IMG_0001.jpg`). This forces a unique filename (`name_1.jpg`, ...) instead."""

    OVERWRITE_EXISTING_FILES = False


content_storage = SafeFileSystemStorage(path=str(settings.media_root / "content"))
broadcast_storage = SafeFileSystemStorage(path=str(settings.media_root / "broadcast"))
