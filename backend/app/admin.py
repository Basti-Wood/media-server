import logging

from fastapi import APIRouter, HTTPException, Query
from pydantic import Field
from sqlalchemy import delete, select

from .auth import Admin, Db, google_callback_uri, settings
from .catalog import MediaKind, Payload, usable_media
from .config import config
from .models import Media, MediaCover, Release, Source, now

router = APIRouter(prefix="/api/v1/admin")
logger = logging.getLogger(__name__)


class Preferences(Payload):
    app_name: str = Field(min_length=1, max_length=70)
    update_minutes: int = Field(ge=10, le=1440)
    youtube_enabled: bool
    vimeo_enabled: bool
    streams_enabled: bool
    links_enabled: bool
    tmdb_enabled: bool
    mangadex_enabled: bool
    doodstream_enabled: bool | None = None
    tvmaze_enabled: bool | None = None


def describe(prefs):
    return {key: getattr(prefs, key) for key in Preferences.model_fields} | {
        "last_refresh": prefs.last_refresh,
        "refresh_message": prefs.refresh_message,
        "refresh_pending": prefs.refresh_requested_at is not None,
        "video_origins": config.video_origins,
        "release_url_origins": config.release_url_origins,
        "google_configured": config.google_enabled,
        "google_redirect_uri": google_callback_uri(),
        "tmdb_configured": bool(config.tmdb_token),
        "doodstream_configured": config.doodstream_configured,
        "video_upload_mb": config.video_limit // (1024 * 1024),
        "epub_upload_mb": config.book_limit // (1024 * 1024),
        "origin": config.origin,
    }


@router.get("/settings")
def get_settings(_: Admin, db: Db):
    return describe(settings(db))


@router.put("/settings")
def save_settings(payload: Preferences, _: Admin, db: Db):
    prefs = settings(db)
    for key, value in payload.model_dump(exclude_none=True).items():
        setattr(prefs, key, value)
    db.commit()
    return describe(prefs)


@router.post("/refresh", status_code=202)
def refresh_sources(_: Admin, db: Db):
    prefs = settings(db)
    prefs.refresh_requested_at = now()
    db.commit()
    return describe(prefs)


@router.get("/media")
def list_titles(
    user: Admin, db: Db, q: str = Query(default="", max_length=240), kind: MediaKind | None = None,
    offset: int = Query(default=0, ge=0), limit: int = Query(default=40, ge=1, le=100),
):
    query = select(Media.id, Media.title, Media.kind, Media.shared).where(usable_media(user))
    if q.strip():
        query = query.where(Media.title.icontains(q.strip(), autoescape=True))
    if kind:
        query = query.where(Media.kind == kind)
    rows = db.execute(query.order_by(Media.title, Media.id).offset(offset).limit(limit + 1)).mappings().all()
    return {"items": [dict(row) for row in rows[:limit]], "next": offset + limit if len(rows) > limit else None}


@router.delete("/media/{media_id}", status_code=204)
def delete_title(media_id: str, user: Admin, db: Db):
    visible = select(Media.id).where(Media.id == media_id, usable_media(user)).with_for_update()
    if db.scalar(visible) is None:
        raise HTTPException(404, "Titel nicht gefunden.")
    # Follow the same lock order as imports and wait for any active release upload.
    db.scalars(select(Release.id).where(Release.media_id == media_id).order_by(Release.id).with_for_update()).all()
    paths = db.scalars(select(Source.storage_key).join(Release).where(
        Release.media_id == media_id, Source.storage_key.is_not(None),
    )).all()
    if cover := db.scalar(select(MediaCover.storage_key).where(MediaCover.media_id == media_id)):
        paths.append(cover)
    db.execute(delete(Media).where(Media.id == media_id))
    db.commit()
    for path in paths:
        try:
            (config.storage / path).unlink(missing_ok=True)
        except OSError:
            logger.exception("Datei %s eines gelöschten Titels konnte nicht entfernt werden.", path)
