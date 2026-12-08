from fastapi import APIRouter
from pydantic import Field

from .auth import Admin, Db, settings
from .catalog import Payload
from .config import config
from .models import now

router = APIRouter(prefix="/api/v1/admin")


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
