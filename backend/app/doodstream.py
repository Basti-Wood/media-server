import json
import re
import time
from collections import deque
from dataclasses import dataclass
from threading import Lock
from typing import Literal
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from fastapi import APIRouter, HTTPException, Query
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth import Admin, Db, settings
from .catalog import LOAD_MEDIA, Payload, find_media, release_key, require_edit
from .config import config
from .models import DoodStreamBinding, LibraryEntry, Media, Release, Source, now
from .sources import VIDEO_KINDS

router = APIRouter(prefix="/api/v1/admin/doodstream")
API_BASE = "https://doodapi.co/api"
FOLDER_ID = r"^[1-9][0-9]{0,31}$"
FILE_CODE = re.compile(r"[A-Za-z0-9_-]{3,80}")
VIDEO_EXTENSION = re.compile(r"\.(?:mp4|mkv|avi|mov|webm|m4v|ts)$", re.IGNORECASE)
EPISODE_NUMBER = r"(\d{1,5}(?:[.,]\d{1,3})?)(?=$|[^A-Za-z0-9])"
SEASON_EPISODE = (
    re.compile(r"(?<![A-Za-z0-9])s(?:eason)?[ ._-]*(\d{1,3})[ ._-]*e(?:p(?:isode)?)?[ ._-]*" + EPISODE_NUMBER, re.I),
    re.compile(r"(?<![A-Za-z0-9])(\d{1,2})x" + EPISODE_NUMBER, re.I),
)
EPISODE_ONLY = re.compile(r"(?<![A-Za-z0-9])(?:folge|episode|ep|e)[ ._-]*" + EPISODE_NUMBER, re.I)
SEASON_FOLDER = re.compile(r"(?:staffel|season|s)[ ._-]*(\d{1,3})", re.I)
API_LOCK = Lock()
next_request_at = 0.0


class DoodStreamError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class Folder:
    id: str
    name: str


@dataclass(frozen=True)
class Video:
    code: str
    title: str
    season: int
    number: str


def api_result(route: Literal["folder/list", "file/list"], **params) -> dict:
    global next_request_at
    with API_LOCK:
        time.sleep(max(0, next_request_at - time.monotonic()))
        next_request_at = time.monotonic() + 0.25
    query = urlencode({"key": config.doodstream_api_key, **params})
    request = Request(f"{API_BASE}/{route}?{query}", headers={"Accept": "application/json"})
    try:
        # The API key is a query parameter. Keep it out of request logs and redirects.
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            data = response.read(4 * 1024**2 + 1)
        if len(data) > 4 * 1024**2:
            raise DoodStreamError("Die DoodStream-Antwort ist zu groß.")
        envelope = json.loads(data)
    except (OSError, ValueError):
        raise DoodStreamError("DoodStream konnte die Dateiliste nicht liefern.") from None
    if not isinstance(envelope, dict) or str(envelope.get("status")) != "200":
        raise DoodStreamError("DoodStream hat die Anfrage abgelehnt. Prüfe den API-Zugriff.")
    result = envelope.get("result")
    if not isinstance(result, dict):
        raise DoodStreamError("Die DoodStream-Antwort hat ein unbekanntes Format.")
    return result


def folders(parent: str) -> list[Folder]:
    data = api_result("folder/list", fld_id=parent, only_folders=1).get("folders")
    if not isinstance(data, list):
        raise DoodStreamError("DoodStream hat keine gültige Ordnerliste geliefert.")
    result = []
    for item in data:
        if not isinstance(item, dict):
            raise DoodStreamError("Ein DoodStream-Ordner konnte nicht gelesen werden.")
        folder_id, name = str(item.get("fld_id", "")), item.get("name")
        if not re.fullmatch(FOLDER_ID, folder_id) or not isinstance(name, str):
            raise DoodStreamError("Ein DoodStream-Ordner konnte nicht gelesen werden.")
        result.append(Folder(folder_id, name.strip()[:240] or f"Ordner {folder_id}"))
    return result


def files(folder_id: str):
    expected_pages = None
    seen = set()
    for page in range(1, 51):
        result = api_result("file/list", fld_id=folder_id, page=page, per_page=200)
        items = result.get("files")
        try:
            pages = int(result["total_pages"])
        except (KeyError, TypeError, ValueError, OverflowError):
            raise DoodStreamError("DoodStream hat keine gültige Seitenzahl geliefert.") from None
        if expected_pages is None:
            expected_pages = pages
        if not isinstance(items, list) or not 0 <= pages <= 50 or pages != expected_pages or (not items and page < pages):
            raise DoodStreamError("Die DoodStream-Dateiliste konnte nicht vollständig geladen werden.")
        for item in items:
            if not isinstance(item, dict) or str(item.get("fld_id", folder_id)) != folder_id:
                raise DoodStreamError("Eine Datei in der DoodStream-Liste gehört zu einem anderen Ordner.")
            code = item.get("file_code")
            if not isinstance(code, str) or not FILE_CODE.fullmatch(code) or code in seen:
                raise DoodStreamError("Die DoodStream-Dateiliste enthält einen ungültigen oder doppelten Eintrag.")
            seen.add(code)
            yield item
        if page >= pages:
            return


def episode(title: str, default_season: int) -> tuple[int, str] | None:
    stem = VIDEO_EXTENSION.sub("", title.strip())
    for pattern in SEASON_EPISODE:
        if match := pattern.search(stem):
            return int(match[1]), match[2]
    if match := EPISODE_ONLY.search(stem):
        return default_season, match[1]
    if re.fullmatch(EPISODE_NUMBER, stem):
        return default_season, stem
    return None


def folder_videos(folder_id: str, default_season: int, kind: str) -> list[Video]:
    queue = deque([(folder_id, default_season)])
    visited = set()
    videos = {}
    while queue:
        current, season = queue.popleft()
        if current in visited:
            continue
        if len(visited) >= 60:
            raise DoodStreamError("Der gewählte DoodStream-Ordner enthält zu viele Unterordner.")
        visited.add(current)
        for file in files(current):
            title, code = file.get("title"), file.get("file_code")
            if not isinstance(title, str):
                raise DoodStreamError("Eine DoodStream-Datei konnte nicht gelesen werden.")
            if file.get("canplay") not in (1, "1") or file.get("public") not in (1, "1"):
                continue
            position = (1, "1") if kind == "film" else episode(title, season)
            if position:
                videos[code] = Video(code, title, *position)
        for child in folders(current):
            named_season = SEASON_FOLDER.fullmatch(child.name)
            queue.append((child.id, int(named_season[1]) if named_season else season))
    return list(videos.values())


def active_for(db: Session):
    if config.doodstream_configured and settings(db).doodstream_enabled:
        return db.scalars(select(DoodStreamBinding.media_id).order_by(DoodStreamBinding.media_id)).all()
    return []


def apply_videos(db: Session, media: Media, binding: DoodStreamBinding, videos: list[Video]) -> int:
    stamp = now()
    first_sync = binding.last_synced_at is None
    releases = {(release.season, release.key): release for release in media.releases}
    incoming = {}
    for video in videos:
        key, order = release_key(video.number, 0)
        incoming[video.code] = (video, (video.season, key), order)

    existing = {}
    for position, release in releases.items():
        for source in list(release.sources):
            if source.provider != "doodstream":
                continue
            code = (source.external_id or "").removeprefix("doodstream:")
            if code in incoming and incoming[code][1] == position:
                existing[code] = source
            else:
                release.sources.remove(source)

    imported = 0
    for code, (video, position, order) in incoming.items():
        release = releases.get(position)
        if release is None:
            release = Release(
                media=media, season=video.season, key=position[1],
                number=video.number, sort_number=order, title=VIDEO_EXTENSION.sub("", video.title)[:220],
            )
            db.add(release)
            releases[position] = release
        url = f"{config.doodstream_embed_origin}/e/{code}"
        source = existing.get(code) or next((item for item in release.sources if item.url == url), None)
        if source is None:
            source = Source(release=release, label="DoodStream")
            db.add(source)
        source.kind = "embed"
        source.provider = "doodstream"
        source.language = media.language
        source.external_id = f"doodstream:{code}"
        source.url = url
        if release.available_at is None:
            release.available_at = min(stamp, media.created_at - 1) if first_sync else stamp
            if not first_sync:
                imported += 1

    for release in releases.values():
        if not release.sources:
            release.available_at = None
    binding.last_synced_at = stamp
    binding.sync_error = None
    db.commit()
    return imported


def refresh(db: Session, media_id: str) -> int:
    binding = db.get(DoodStreamBinding, media_id)
    media = db.get(Media, media_id)
    if binding is None or media is None or not config.doodstream_configured or not settings(db).doodstream_enabled:
        return 0
    folder_id, season, kind = binding.folder_id, binding.default_season, media.kind
    db.rollback()
    videos = folder_videos(folder_id, season, kind)
    media = db.scalar(select(Media).where(Media.id == media_id).options(LOAD_MEDIA).with_for_update())
    if media is None or not settings(db).doodstream_enabled:
        return 0
    binding = db.scalar(select(DoodStreamBinding).where(
        DoodStreamBinding.media_id == media_id
    ).with_for_update())
    if binding is None or (binding.folder_id, binding.default_season) != (folder_id, season):
        return 0
    return apply_videos(db, media, binding, videos)


class ImportRequest(Payload):
    folder_id: str = Field(pattern=FOLDER_ID)
    folder_name: str = Field(min_length=1, max_length=240)
    media_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")
    title: str | None = Field(default=None, min_length=1, max_length=240)
    kind: Literal["series", "anime", "film"] = "series"
    default_season: int = Field(default=1, ge=0, le=999)


def require_enabled(db: Session):
    prefs = settings(db)
    if not config.doodstream_configured or not prefs.doodstream_enabled:
        raise HTTPException(503, "DoodStream muss auf dem Server eingerichtet und aktiviert sein.")
    return prefs


@router.get("/folders")
def folder_list(_: Admin, db: Db, parent: str = Query(default="0", pattern=r"^(?:0|[1-9][0-9]{0,31})$")):
    require_enabled(db)
    db.rollback()
    try:
        return sorted(folders(parent), key=lambda folder: folder.name.casefold())
    except DoodStreamError as error:
        raise HTTPException(502, str(error)) from None


@router.get("/bindings/{media_id}")
def binding_status(media_id: str, admin: Admin, db: Db):
    media = find_media(db, admin, media_id)
    require_edit(media, admin)
    binding = db.get(DoodStreamBinding, media.id)
    if binding is None:
        return None
    return {
        "folder_id": binding.folder_id, "folder_name": binding.folder_name,
        "default_season": binding.default_season, "last_synced_at": binding.last_synced_at,
        "sync_error": binding.sync_error,
    }


@router.post("/import", status_code=202)
def import_folder(payload: ImportRequest, admin: Admin, db: Db):
    prefs = require_enabled(db)
    occupied = db.scalar(select(DoodStreamBinding).where(DoodStreamBinding.folder_id == payload.folder_id))
    if occupied is not None and payload.media_id is not None and occupied.media_id != payload.media_id:
        raise HTTPException(409, "Dieser DoodStream-Ordner ist bereits einem Titel zugeordnet.")
    media_id = payload.media_id or (occupied.media_id if occupied else None)
    if media_id:
        media = find_media(db, admin, media_id)
        require_edit(media, admin)
        if media.kind not in VIDEO_KINDS:
            raise HTTPException(422, "DoodStream-Ordner gehören zu Serien, Anime oder Filmen.")
    else:
        media = Media(owner_id=admin.id, kind=payload.kind, title=payload.title or payload.folder_name)
        db.add(media)
        db.flush()
        db.add(LibraryEntry(user_id=admin.id, media_id=media.id))

    binding = db.get(DoodStreamBinding, media.id)
    if binding is None:
        binding = DoodStreamBinding(media_id=media.id)
        db.add(binding)
    if binding.folder_id != payload.folder_id or binding.default_season != payload.default_season:
        binding.last_synced_at = None
        binding.sync_error = None
    binding.folder_id = payload.folder_id
    binding.folder_name = payload.folder_name
    binding.default_season = payload.default_season
    prefs.refresh_requested_at = now()
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Der DoodStream-Ordner wurde bereits verknüpft.") from None
    return {"id": media.id}
