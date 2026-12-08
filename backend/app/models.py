import time
from uuid import uuid4

from sqlalchemy import BigInteger, Boolean, CheckConstraint, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def uid() -> str:
    return uuid4().hex


def now() -> int:
    return int(time.time())


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'member')", name="valid_user_role"),
        CheckConstraint("status IN ('pending', 'active', 'blocked')", name="valid_user_status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    username: Mapped[str | None] = mapped_column(String(80), unique=True)
    password_hash: Mapped[str | None] = mapped_column(Text)
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True)
    email: Mapped[str | None] = mapped_column(String(320))
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(12), default="member")
    status: Mapped[str] = mapped_column(String(12), default="pending")
    created_at: Mapped[int] = mapped_column(BigInteger, default=now)


class AccessSession(Base):
    __tablename__ = "access_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[int] = mapped_column(BigInteger, index=True)


class OAuthFlow(Base):
    __tablename__ = "oauth_flows"

    state_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    nonce: Mapped[str] = mapped_column(String(80))
    verifier: Mapped[str] = mapped_column(String(100))
    expires_at: Mapped[int] = mapped_column(BigInteger, index=True)


class Settings(Base):
    __tablename__ = "settings"
    __table_args__ = (CheckConstraint("id = 1", name="singleton_settings"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    app_name: Mapped[str] = mapped_column(String(70), default="BastiMedia")
    update_minutes: Mapped[int] = mapped_column(Integer, default=30)
    youtube_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    vimeo_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    streams_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    links_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    tmdb_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    mangadex_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    doodstream_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    tvmaze_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_refresh: Mapped[int | None] = mapped_column(BigInteger)
    refresh_requested_at: Mapped[int | None] = mapped_column(BigInteger)
    refresh_message: Mapped[str | None] = mapped_column(String(180))


class Media(Base):
    __tablename__ = "media"
    __table_args__ = (UniqueConstraint("owner_id", "provider", "external_id", name="uq_owner_provider_media"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(12), index=True)
    title: Mapped[str] = mapped_column(String(240))
    description: Mapped[str] = mapped_column(Text, default="")
    author: Mapped[str] = mapped_column(String(240), default="")
    cover_url: Mapped[str | None] = mapped_column(Text)
    shared: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    provider: Mapped[str | None] = mapped_column(String(24))
    external_id: Mapped[str | None] = mapped_column(String(120))
    language: Mapped[str] = mapped_column(String(12), default="en")
    provider_checked_at: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[int] = mapped_column(BigInteger, default=now)

    custom_cover: Mapped["MediaCover | None"] = relationship(lazy="selectin", cascade="all, delete-orphan")
    releases: Mapped[list["Release"]] = relationship(
        back_populates="media", cascade="all, delete-orphan", order_by="(Release.season, Release.sort_number, Release.id)"
    )


class MediaCover(Base):
    __tablename__ = "media_covers"

    media_id: Mapped[str] = mapped_column(ForeignKey("media.id", ondelete="CASCADE"), primary_key=True)
    storage_key: Mapped[str] = mapped_column(String(80), unique=True)


class TVmazeBinding(Base):
    __tablename__ = "tvmaze_bindings"

    media_id: Mapped[str] = mapped_column(ForeignKey("media.id", ondelete="CASCADE"), primary_key=True)
    show_id: Mapped[int] = mapped_column(Integer, index=True)
    last_synced_at: Mapped[int | None] = mapped_column(BigInteger)
    sync_error: Mapped[str | None] = mapped_column(String(180))


class ReleaseTemplate(Base):
    __tablename__ = "release_templates"

    media_id: Mapped[str] = mapped_column(ForeignKey("media.id", ondelete="CASCADE"), primary_key=True)
    pattern: Mapped[str] = mapped_column(String(1800))
    daily_minute: Mapped[int] = mapped_column(Integer)
    start_season: Mapped[int] = mapped_column(Integer)
    start_number: Mapped[int] = mapped_column(Integer)
    next_season: Mapped[int] = mapped_column(Integer)
    next_number: Mapped[int] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    initial_complete: Mapped[bool] = mapped_column(Boolean, default=False)
    probe_day: Mapped[str | None] = mapped_column(String(10))
    probe_count: Mapped[int] = mapped_column(Integer, default=0)
    next_check_at: Mapped[int] = mapped_column(BigInteger, index=True)
    last_checked_at: Mapped[int | None] = mapped_column(BigInteger)
    sync_error: Mapped[str | None] = mapped_column(String(180))
    revision: Mapped[int] = mapped_column(Integer, default=1)


class DoodStreamBinding(Base):
    __tablename__ = "doodstream_bindings"
    __table_args__ = (
        CheckConstraint("default_season BETWEEN 0 AND 999", name="valid_doodstream_season"),
    )

    media_id: Mapped[str] = mapped_column(ForeignKey("media.id", ondelete="CASCADE"), primary_key=True)
    folder_id: Mapped[str] = mapped_column(String(32), unique=True)
    folder_name: Mapped[str] = mapped_column(String(240))
    default_season: Mapped[int] = mapped_column(Integer)
    last_synced_at: Mapped[int | None] = mapped_column(BigInteger)
    sync_error: Mapped[str | None] = mapped_column(String(180))


class Release(Base):
    __tablename__ = "releases"
    __table_args__ = (UniqueConstraint("media_id", "season", "key", name="uq_media_release"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    media_id: Mapped[str] = mapped_column(ForeignKey("media.id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(90))
    season: Mapped[int] = mapped_column(Integer, default=1)
    number: Mapped[str] = mapped_column(String(90))
    sort_number: Mapped[float] = mapped_column(Float)
    title: Mapped[str] = mapped_column(String(220), default="")
    announced_at: Mapped[int | None] = mapped_column(BigInteger)
    available_at: Mapped[int | None] = mapped_column(BigInteger)

    media: Mapped[Media] = relationship(back_populates="releases")
    sources: Mapped[list["Source"]] = relationship(back_populates="release", cascade="all, delete-orphan")


class Source(Base):
    __tablename__ = "sources"
    __table_args__ = (
        UniqueConstraint("release_id", "external_id", name="uq_release_external_source"),
        UniqueConstraint("release_id", "url", name="uq_release_source_url"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    release_id: Mapped[str] = mapped_column(ForeignKey("releases.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(12))
    provider: Mapped[str] = mapped_column(String(32))
    label: Mapped[str] = mapped_column(String(100))
    language: Mapped[str] = mapped_column(String(12), default="")
    url: Mapped[str | None] = mapped_column(Text)
    external_id: Mapped[str | None] = mapped_column(String(180))
    storage_key: Mapped[str | None] = mapped_column(String(80), unique=True)
    mime: Mapped[str | None] = mapped_column(String(80))
    file_size: Mapped[int | None] = mapped_column(BigInteger)
    original_name: Mapped[str | None] = mapped_column(String(180))
    has_cover: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[int] = mapped_column(BigInteger, default=now)

    release: Mapped[Release] = relationship(back_populates="sources")


class LibraryEntry(Base):
    __tablename__ = "library_entries"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    media_id: Mapped[str] = mapped_column(ForeignKey("media.id", ondelete="CASCADE"), primary_key=True)
    followed_at: Mapped[int] = mapped_column(BigInteger, default=now)
    status: Mapped[str] = mapped_column(String(16), default="planned")
    favorite: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str] = mapped_column(Text, default="")


class Progress(Base):
    __tablename__ = "progress"
    __table_args__ = (Index("ix_progress_user_updated", "user_id", "updated_at"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    release_id: Mapped[str] = mapped_column(ForeignKey("releases.id", ondelete="CASCADE"), primary_key=True)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id", ondelete="SET NULL"))
    seconds: Mapped[float | None] = mapped_column(Float)
    duration: Mapped[float | None] = mapped_column(Float)
    cfi: Mapped[str | None] = mapped_column(String(500))
    page: Mapped[int | None] = mapped_column(Integer)
    finished: Mapped[bool] = mapped_column(Boolean, default=False)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[int] = mapped_column(BigInteger, default=now)


class Bookmark(Base):
    __tablename__ = "bookmarks"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    release_id: Mapped[str] = mapped_column(ForeignKey("releases.id", ondelete="CASCADE"), index=True)
    cfi: Mapped[str] = mapped_column(String(500))
    label: Mapped[str] = mapped_column(String(160))
    created_at: Mapped[int] = mapped_column(BigInteger, default=now)
