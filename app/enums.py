import enum


class MediaKind(str, enum.Enum):
    photo = "photo"
    video = "video"
    audio = "audio"


class BroadcastTarget(str, enum.Enum):
    all = "all"
    subset = "subset"


class BroadcastStatus(str, enum.Enum):
    draft = "draft"
    sending = "sending"
    completed = "completed"
    failed = "failed"


class RecipientStatus(str, enum.Enum):
    pending = "pending"
    sent = "sent"
    failed = "failed"
