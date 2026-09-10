from __future__ import annotations

import datetime

from fastapi_storages.integrations.sqlalchemy import FileType
from sqlalchemy import BigInteger, ForeignKey, Text, UniqueConstraint, event, select
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.enums import BroadcastStatus, BroadcastTarget, MediaKind, RecipientStatus
from app.storage import broadcast_storage, content_storage


def utcnow() -> datetime.datetime:
    """Current UTC time as a naive datetime. `datetime.utcnow()` is
    deprecated in Python 3.12, but `now(UTC)` returns a timezone-aware value
    which these columns (plain DateTime) don't store — so drop the tzinfo to
    keep the stored values consistent."""
    return datetime.datetime.now(datetime.UTC).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Bale's own user id — kept separate from our surrogate `id` so a future
    # website/app user without a Bale account can still be a `User` row.
    bale_user_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    first_name: Mapped[str | None] = mapped_column(default=None)
    last_name: Mapped[str | None] = mapped_column(default=None)
    username: Mapped[str | None] = mapped_column(default=None)
    joined_at: Mapped[datetime.datetime] = mapped_column(default=utcnow)
    last_seen_at: Mapped[datetime.datetime | None] = mapped_column(default=None)
    is_blocked: Mapped[bool] = mapped_column(default=False)

    def __str__(self) -> str:
        return self.username or self.first_name or f"کاربر #{self.id}"


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    # RESTRICT (not CASCADE): a non-programmer admin must empty a category
    # before deleting it, so one click can't wipe an entire subtree.
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), default=None
    )
    title: Mapped[str]
    sort_order: Mapped[int] = mapped_column(default=0)
    is_active: Mapped[bool] = mapped_column(default=True)

    parent: Mapped[Category | None] = relationship(
        remote_side=[id], back_populates="children"
    )
    children: Mapped[list[Category]] = relationship(
        back_populates="parent", order_by="Category.sort_order"
    )
    contents: Mapped[list[Content]] = relationship(
        back_populates="category", order_by="Content.sort_order"
    )

    @property
    def breadcrumb(self) -> str:
        """Full path from the root, for a readable flat admin list —
        SQLAdmin has no native tree widget."""
        parts = [self.title]
        node = self.parent
        while node is not None:
            parts.append(node.title)
            node = node.parent
        return " › ".join(reversed(parts))

    def __str__(self) -> str:
        return self.title


@event.listens_for(Category, "before_insert")
@event.listens_for(Category, "before_update")
def _prevent_category_cycle(mapper, connection, target: Category) -> None:
    """SQLAdmin's auto-generated parent dropdown doesn't stop an admin from
    picking a category as its own ancestor. Walk the proposed parent chain
    and reject it before it can create a cycle in the tree."""
    if target.parent_id is None:
        return
    if target.id is not None and target.parent_id == target.id:
        raise ValueError("یک دسته نمی‌تواند زیرمجموعه‌ی خودش باشد.")
    if target.id is None:
        return  # brand-new row: can't yet be an ancestor of anything
    visited: set[int] = set()
    current_id = target.parent_id
    while current_id is not None:
        if current_id == target.id:
            raise ValueError("این جابجایی یک حلقه در درخت دسته‌بندی ایجاد می‌کند.")
        if current_id in visited:
            break
        visited.add(current_id)
        row = connection.execute(
            select(Category.__table__.c.parent_id).where(
                Category.__table__.c.id == current_id
            )
        ).first()
        current_id = row[0] if row else None


class Content(Base):
    """One training item shown to a patient: optional text plus, optionally,
    one photo, one video and/or one audio file (via `ContentMedia`) — all
    filled in on a single admin form and sent together when a patient opens
    the item."""

    __tablename__ = "contents"

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT")
    )
    title: Mapped[str | None] = mapped_column(default=None)
    text_body: Mapped[str | None] = mapped_column(Text, default=None)
    sort_order: Mapped[int] = mapped_column(default=0)
    is_active: Mapped[bool] = mapped_column(default=True)

    category: Mapped[Category] = relationship(back_populates="contents")
    media: Mapped[list[ContentMedia]] = relationship(
        back_populates="content", order_by="ContentMedia.sort_order", cascade="all, delete-orphan"
    )

    @property
    def category_breadcrumb(self) -> str:
        return self.category.breadcrumb if self.category else ""

    @property
    def media_count(self) -> int:
        return len(self.media)

    @property
    def summary(self) -> str:
        """Short descriptive label — used in admin dropdowns (e.g. picking
        which item a media attachment belongs to) and as the bot's button
        label when a category lists multiple items. Deliberately doesn't
        touch `self.media`: this runs in places (like SQLAdmin's FK-dropdown
        population) where that relationship isn't eagerly loaded, and a lazy
        load there fails outside the request's async context."""
        if self.title:
            return self.title
        if self.text_body:
            return self.text_body[:40]
        return f"آیتم #{self.id}"

    def __str__(self) -> str:
        return self.summary


class ContentMedia(Base):
    """One photo/video/audio file attached to a `Content` item. At most one
    of each kind per item (enforced below) — the admin form presents this as
    three optional upload slots (photo/video/audio) alongside the item's
    text, all on one screen, sent together when a patient opens the item."""

    __tablename__ = "content_media"
    __table_args__ = (UniqueConstraint("content_id", "kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    content_id: Mapped[int] = mapped_column(ForeignKey("contents.id", ondelete="CASCADE"))
    kind: Mapped[MediaKind]
    file: Mapped[str] = mapped_column(FileType(storage=content_storage))
    caption: Mapped[str | None] = mapped_column(Text, default=None)
    sort_order: Mapped[int] = mapped_column(default=0)

    content: Mapped[Content] = relationship(back_populates="media")

    def __str__(self) -> str:
        return f"{self.kind.value} #{self.id}"


class BroadcastMessage(Base):
    """One broadcast: optional text plus, optionally, one photo/video/audio
    each (via `BroadcastMedia`) — same combinable-parts idea as `Content` —
    plus optional buttons (via `BroadcastButton`) shown under the message,
    each revealing its own feedback text (e.g. a "درست بود"/"غلط بود" quiz)
    when a recipient taps it."""

    __tablename__ = "broadcast_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime.datetime] = mapped_column(default=utcnow)
    text_body: Mapped[str | None] = mapped_column(Text, default=None)
    target: Mapped[BroadcastTarget] = mapped_column(default=BroadcastTarget.all)
    status: Mapped[BroadcastStatus] = mapped_column(default=BroadcastStatus.draft)
    total_recipients: Mapped[int] = mapped_column(default=0)
    sent_count: Mapped[int] = mapped_column(default=0)
    failed_count: Mapped[int] = mapped_column(default=0)

    recipients: Mapped[list[BroadcastRecipient]] = relationship(
        back_populates="broadcast", cascade="all, delete-orphan"
    )
    media: Mapped[list[BroadcastMedia]] = relationship(
        back_populates="broadcast", order_by="BroadcastMedia.sort_order", cascade="all, delete-orphan"
    )
    buttons: Mapped[list[BroadcastButton]] = relationship(
        back_populates="broadcast", order_by="BroadcastButton.sort_order", cascade="all, delete-orphan"
    )

    @property
    def summary(self) -> str:
        # Deliberately doesn't touch `self.media`/`self.buttons` — see
        # `Content.summary` for why touching an unloaded relationship here
        # would be unsafe.
        if self.text_body:
            return self.text_body[:40]
        return f"پیام #{self.id}"

    def __str__(self) -> str:
        return f"پیام همگانی #{self.id} ({self.status.value})"


class BroadcastMedia(Base):
    """One photo/video/audio file attached to a `BroadcastMessage`. At most
    one of each kind (enforced below), same shape as `ContentMedia`."""

    __tablename__ = "broadcast_media"
    __table_args__ = (UniqueConstraint("broadcast_id", "kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    broadcast_id: Mapped[int] = mapped_column(
        ForeignKey("broadcast_messages.id", ondelete="CASCADE")
    )
    kind: Mapped[MediaKind]
    file: Mapped[str] = mapped_column(FileType(storage=broadcast_storage))
    caption: Mapped[str | None] = mapped_column(Text, default=None)
    sort_order: Mapped[int] = mapped_column(default=0)

    broadcast: Mapped[BroadcastMessage] = relationship(back_populates="media")

    def __str__(self) -> str:
        return f"{self.kind.value} #{self.id}"


class BroadcastButton(Base):
    """One button shown under a broadcast message. `response_text` is shown
    to the recipient (as a popup) when they tap this button — e.g. a quiz
    question's buttons each revealing "درست بود" / "غلط بود"."""

    __tablename__ = "broadcast_buttons"

    id: Mapped[int] = mapped_column(primary_key=True)
    broadcast_id: Mapped[int] = mapped_column(
        ForeignKey("broadcast_messages.id", ondelete="CASCADE")
    )
    label: Mapped[str]
    response_text: Mapped[str] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(default=0)

    broadcast: Mapped[BroadcastMessage] = relationship(back_populates="buttons")

    def __str__(self) -> str:
        return self.label


class BroadcastRecipient(Base):
    __tablename__ = "broadcast_recipients"
    __table_args__ = (UniqueConstraint("broadcast_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    broadcast_id: Mapped[int] = mapped_column(
        ForeignKey("broadcast_messages.id", ondelete="CASCADE")
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[RecipientStatus] = mapped_column(default=RecipientStatus.pending)
    sent_at: Mapped[datetime.datetime | None] = mapped_column(default=None)
    error_message: Mapped[str | None] = mapped_column(default=None)

    broadcast: Mapped[BroadcastMessage] = relationship(back_populates="recipients")
    user: Mapped[User] = relationship()
