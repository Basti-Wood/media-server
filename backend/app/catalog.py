import re
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from starlette.concurrency import run_in_threadpool

from .auth import Db, Viewer, settings
from .config import config
from .models import Bookmark, LibraryEntry, Media, MediaCover, Progress, Release, Source, TVmazeBinding, User, now, uid
from .sources import (
    COMIC_KINDS, VIDEO_KINDS, authorize_external, configured_stream, cover_url,
    inline_page, link_url, mangadex_chapter, ordered_sources,
)
from .storage import book_cover, file_name, new_temporary, receive, safe_cover, safe_epub, video_format

router = APIRouter(prefix="/api/v1")
MediaKind = Literal["anime", "series", "film", "manga", "manhwa", "manhua", "epub"]
LibraryStatus = Literal["watching", "reading", "planned", "completed", "on_hold", "dropped"]
LOAD_MEDIA = selectinload(Media.releases).selectinload(Release.sources)


class Payload(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False)


class MediaFields(Payload):
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=6000)
    author: str = Field(default="", max_length=240)
    cover: str | None = Field(default=None, max_length=900)
    shared: bool = False
    language: str = Field(default="en", pattern=r"^[a-z]{2,3}(-[a-z]{2,8})?$")


class MediaInput(MediaFields):
    kind: MediaKind
    provider: Literal["tmdb", "mangadex"] | None = None
    external_id: str | None = Field(default=None, max_length=120)


class ReleaseInput(Payload):
    number: str = Field(min_length=1, max_length=90)
    title: str = Field(default="", max_length=220)
    season: int = Field(default=1, ge=0, le=999)
    announced_at: int | None = Field(default=None, ge=0, le=253402300799)


class ExternalInput(Payload):
    kind: Literal["link", "embed", "stream"]
    url: str = Field(min_length=1, max_length=2500)
    label: str = Field(default="", max_length=100)
    language: str = Field(default="", pattern=r"^([a-z]{2,3}(-[a-z]{2,8})?)?$")


class LibraryInput(Payload):
    status: LibraryStatus = "planned"
    favorite: bool = False
    notes: str = Field(default="", max_length=4000)


class ProgressInput(Payload):
    revision: int = Field(ge=0)
    source_id: str | None = Field(default=None, max_length=32)
    seconds: float | None = Field(default=None, ge=0, le=864000)
    duration: float | None = Field(default=None, gt=0, le=864000)
    cfi: str | None = Field(default=None, max_length=500, pattern=r"^epubcfi\(.+\)$")
    page: int | None = Field(default=None, ge=0, le=100000)
    finished: bool | None = None


class BookmarkInput(Payload):
    cfi: str = Field(max_length=500, pattern=r"^epubcfi\(.+\)$")
    label: str = Field(min_length=1, max_length=160)


def usable_media(user: User):
    return or_(Media.owner_id == user.id, Media.shared.is_(True))


def can_edit(media: Media, user: User) -> bool:
    return media.owner_id == user.id or (media.shared and user.role == "admin")


def require_edit(media: Media, user: User):
    if user.status != "active" or not can_edit(media, user):
        raise HTTPException(403, "Du brauchst Bearbeitungsrechte für diesen Titel.")


def find_media(db: Session, user: User, media_id: str) -> Media:
    media = db.scalar(select(Media).where(Media.id == media_id, usable_media(user)).options(LOAD_MEDIA))
    if media is None:
        raise HTTPException(404, "Titel nicht gefunden.")
    return media


def find_release(db: Session, user: User, release_id: str, *, lock: bool = False) -> Release:
    query = select(Release).join(Media).where(Release.id == release_id, usable_media(user))
    if lock:
        query = query.with_for_update(of=Release).execution_options(populate_existing=True)
    release = db.scalar(query)
    if release is None:
        raise HTTPException(404, "Folge oder Kapitel nicht gefunden.")
    return release


def add_entry(db: Session, media_id: str, user_id: str) -> LibraryEntry:
    entry = db.get(LibraryEntry, (user_id, media_id))
    if entry is not None:
        return entry
    try:
        with db.begin_nested():
            entry = LibraryEntry(user_id=user_id, media_id=media_id)
            db.add(entry)
            db.flush()
    except IntegrityError:
        entry = db.get(LibraryEntry, (user_id, media_id))
        if entry is None:
            raise
    return entry


def release_key(value: str, fallback: float) -> tuple[str, float]:
    if re.fullmatch(r"[0-9]{1,9}(?:[.,][0-9]{1,6})?", value):
        number = Decimal(value.replace(",", "."))
        return format(number.normalize(), "f"), float(number)
    return " ".join(value.casefold().split()), fallback


def new_release(db: Session, media: Media, payload: ReleaseInput) -> Release:
    last = db.scalar(select(func.max(Release.sort_number)).where(
        Release.media_id == media.id, Release.season == payload.season
    )) or 0
    key, sort_number = release_key(payload.number, last + 1)
    release = Release(
        media_id=media.id, key=key, sort_number=sort_number,
        number=payload.number, season=payload.season, title=payload.title,
        announced_at=payload.announced_at,
    )
    db.add(release)
    return release


def catalog_id(kind: str, provider: str | None, external: str | None) -> str | None:
    if provider is None and external is None:
        return None
    if provider == "tmdb" and external and kind in VIDEO_KINDS and re.fullmatch(r"(?:tv|movie):[0-9]+", external):
        return external
    if provider == "mangadex" and external and kind in COMIC_KINDS:
        try:
            return str(UUID(external))
        except ValueError:
            pass
    raise HTTPException(422, "Katalogquelle und Medienart passen nicht zusammen.")


def source_view(source: Source, enabled: bool = True, prefs=None) -> dict:
    url = f"/api/v1/files/{source.id}" if source.kind == "upload" else source.url
    parts = link_url(source) if enabled else None
    return {
        "id": source.id, "kind": source.kind, "provider": source.provider,
        "label": source.label, "language": source.language, "url": url,
        "mime": source.mime, "original_name": source.original_name, "enabled": enabled,
        "inline_page": inline_page(parts),
        "native_stream": bool(parts and prefs and prefs.streams_enabled and configured_stream(parts)),
        "chapter_reader": bool(parts and prefs and prefs.mangadex_enabled and mangadex_chapter(parts)),
    }


def progress_view(progress: Progress | None) -> dict:
    if not progress:
        return {"revision": 0, "source_id": None, "seconds": None, "duration": None, "cfi": None, "page": None, "finished": False, "updated_at": None}
    return {key: getattr(progress, key) for key in ("revision", "source_id", "seconds", "duration", "cfi", "page", "finished", "updated_at")}


def release_view(release: Release, prefs, progress: Progress | None, edit: bool = False) -> dict:
    available = ordered_sources(release.sources, release.media, prefs)
    sources = [source_view(item, prefs=prefs) for item in available]
    if edit:
        enabled = {item.id for item in available}
        sources.extend(source_view(item, False) for item in release.sources if item.id not in enabled)
    return {
        "id": release.id, "number": release.number, "season": release.season,
        "title": release.title, "announced_at": release.announced_at,
        "available_at": release.available_at if available else None,
        "sources": sources, "progress": progress_view(progress),
    }


def collections(db: Session, user: User, titles: list[Media]) -> tuple[dict, dict]:
    ids = [media.id for media in titles]
    if not ids:
        return {}, {}
    entries = db.scalars(select(LibraryEntry).where(LibraryEntry.user_id == user.id, LibraryEntry.media_id.in_(ids)))
    progress = db.execute(select(Progress, Release.media_id).join(Release).where(
        Progress.user_id == user.id, Release.media_id.in_(ids)
    ))
    by_media = defaultdict(dict)
    for position, media_id in progress:
        by_media[media_id][position.release_id] = position
    return {entry.media_id: entry for entry in entries}, by_media


def media_view(media: Media, user: User, entry: LibraryEntry | None, positions: dict, prefs, details: bool = False) -> dict:
    edit = can_edit(media, user)
    enabled = {release.id: ordered_sources(release.sources, media, prefs) for release in media.releases}
    unfinished = [release for release in media.releases if enabled[release.id] and not (
        release.id in positions and positions[release.id].finished
    )]
    new_count = sum(
        1 for release in unfinished if entry and release.available_at is not None and release.available_at >= entry.followed_at
    )
    in_progress = [
        release for release in unfinished if release.id in positions and (
            positions[release.id].seconds or positions[release.id].cfi or positions[release.id].page is not None
        )
    ]
    latest = max(in_progress, key=lambda release: positions[release.id].updated_at, default=None)
    next_release = latest or (unfinished[0] if unfinished else None)
    owned = any(source.kind == "upload" for sources in enabled.values() for source in sources)
    cover = media.cover_url
    if media.custom_cover:
        cover = f"/api/v1/media/{media.id}/cover?v={media.custom_cover.storage_key}"
    if media.kind == "epub" and cover is None:
        book = next((source for usable in enabled.values() for source in usable if source.kind == "upload" and source.has_cover), None)
        if book:
            cover = f"/api/v1/files/{book.id}/cover"
    response = {
        "id": media.id, "kind": media.kind, "title": media.title, "author": media.author,
        "description": media.description, "cover": cover, "shared": media.shared, "editable": edit,
        "language": media.language, "provider": media.provider, "external_id": media.external_id,
        "owned": owned, "new_count": new_count, "release_count": len(media.releases),
        "status": entry.status if entry else None, "favorite": bool(entry and entry.favorite),
        "notes": entry.notes if entry else "", "next_release": next_release.id if next_release else None,
        "resume": release_view(latest, prefs, positions[latest.id]) if latest else None,
        "created_at": media.created_at,
    }
    if details:
        response["releases"] = [release_view(release, prefs, positions.get(release.id), edit) for release in media.releases]
    return response


@router.get("/home")
def home(db: Db, user: Viewer):
    media = list(db.scalars(
        select(Media).join(LibraryEntry).where(LibraryEntry.user_id == user.id, usable_media(user))
        .options(LOAD_MEDIA).order_by(Media.created_at.desc(), Media.id)
    ))
    entries, positions = collections(db, user, media)
    prefs = settings(db)
    items = [media_view(item, user, entries.get(item.id), positions.get(item.id, {}), prefs) for item in media]
    resume = sorted((item for item in items if item["resume"]), key=lambda item: (
        not item["owned"], -item["resume"]["progress"]["updated_at"]
    ))
    updates = sorted((item for item in items if item["new_count"]), key=lambda item: (not item["owned"], -item["created_at"]))
    return {"resume": resume[:20], "new": updates[:20], "recent": items[:20], "favorites": [item for item in items if item["favorite"]][:20]}


@router.get("/library")
def library(
    db: Db, user: Viewer, scope: Literal["library", "catalog"] = "library",
    kind: MediaKind | None = None, status: LibraryStatus | None = None, owned: bool = False,
    offset: int = Query(default=0, ge=0), limit: int = Query(default=40, ge=1, le=100),
):
    query = select(Media).where(usable_media(user)).options(LOAD_MEDIA).order_by(Media.created_at.desc(), Media.id)
    if scope == "library" or status:
        query = query.join(LibraryEntry).where(LibraryEntry.user_id == user.id)
    if kind:
        query = query.where(Media.kind == kind)
    if status:
        query = query.where(LibraryEntry.status == status)
    if owned:
        local_uploads = select(Source.id).join(Release).where(Release.media_id == Media.id, Source.kind == "upload")
        query = query.where(local_uploads.exists())
    titles = list(db.scalars(query.offset(offset).limit(limit + 1)))
    items = titles[:limit]
    entries, positions = collections(db, user, items)
    prefs = settings(db)
    return {
        "items": [media_view(item, user, entries.get(item.id), positions.get(item.id, {}), prefs) for item in items],
        "next": offset + limit if len(titles) > limit else None,
    }


@router.get("/media/{media_id}")
def get_media(media_id: str, db: Db, user: Viewer):
    media = find_media(db, user, media_id)
    entries, positions = collections(db, user, [media])
    prefs = settings(db)
    result = media_view(media, user, entries.get(media.id), positions.get(media.id, {}), prefs, True)
    title_feeds = []
    if media.provider == "mangadex" and media.external_id and prefs.mangadex_enabled:
        title_feeds.append({
            "name": "MangaDex", "url": f"https://mangadex.org/title/{media.external_id}",
            "checked_at": media.provider_checked_at, "error": None,
        })
    maze = db.get(TVmazeBinding, media.id)
    if maze and prefs.tvmaze_enabled:
        title_feeds.append({
            "name": "TVmaze", "url": f"https://www.tvmaze.com/shows/{maze.show_id}",
            "checked_at": maze.last_synced_at, "error": maze.sync_error,
        })
    return result | {"title_feeds": title_feeds}


@router.get("/media/{media_id}/cover")
def get_custom_cover(media_id: str, db: Db, user: Viewer):
    cover = db.scalar(select(MediaCover).join(Media).where(MediaCover.media_id == media_id, usable_media(user)))
    if cover:
        try:
            data = (config.storage / cover.storage_key).read_bytes()
            return Response(content=data, media_type="image/jpeg")
        except FileNotFoundError:
            pass
    raise HTTPException(404, "Cover nicht gefunden.")


@router.put("/media/{media_id}/cover", status_code=201)
async def upload_cover(media_id: str, request: Request, db: Db, user: Viewer):
    require_edit(find_media(db, user, media_id), user)
    original, sanitized = new_temporary(), None
    try:
        db.rollback()
        await receive(request, original, 10 * 1024**2)
        sanitized = new_temporary()
        await run_in_threadpool(safe_cover, original, sanitized)
        db.refresh(user)
        media = db.scalar(select(Media).where(Media.id == media_id, usable_media(user)).with_for_update())
        if media is None:
            raise HTTPException(404, "Titel nicht gefunden.")
        require_edit(media, user)
        cover = db.get(MediaCover, media.id)
        previous = cover.storage_key if cover else None
        storage_key = uid() + ".jpg"
        stored = config.storage / storage_key
        sanitized.replace(stored)
        try:
            if cover:
                cover.storage_key = storage_key
            else:
                db.add(MediaCover(media_id=media.id, storage_key=storage_key))
            db.commit()
        except Exception:
            stored.unlink(missing_ok=True)
            raise
        if previous:
            (config.storage / previous).unlink(missing_ok=True)
        return {"cover": f"/api/v1/media/{media_id}/cover?v={storage_key}"}
    finally:
        original.unlink(missing_ok=True)
        if sanitized is not None:
            sanitized.unlink(missing_ok=True)


@router.post("/media", status_code=201)
def create_media(payload: MediaInput, db: Db, user: Viewer):
    if payload.shared and user.role != "admin":
        raise HTTPException(403, "Nur Admins können Titel für alle Accounts freigeben.")
    external = catalog_id(payload.kind, payload.provider, payload.external_id)
    media = Media(
        owner_id=user.id, kind=payload.kind, title=payload.title, description=payload.description,
        author=payload.author, cover_url=cover_url(payload.cover), shared=payload.shared,
        language=payload.language, provider=payload.provider, external_id=external,
    )
    db.add(media)
    try:
        db.flush()
        db.add(LibraryEntry(user_id=user.id, media_id=media.id))
        if media.provider == "mangadex":
            settings(db).refresh_requested_at = now()
        db.commit()
    except IntegrityError:
        db.rollback()
        previous = db.scalar(select(Media.id).where(
            Media.owner_id == user.id, Media.provider == payload.provider, Media.external_id == external
        )) if external else None
        if previous:
            return {"id": previous}
        raise
    return {"id": media.id}


@router.put("/media/{media_id}")
def edit_media(media_id: str, payload: MediaFields, db: Db, user: Viewer):
    media = find_media(db, user, media_id)
    require_edit(media, user)
    if media.shared != payload.shared and user.role != "admin":
        raise HTTPException(403, "Die Sichtbarkeit kann ein Admin ändern.")
    if payload.cover is not None or media.custom_cover is None:
        media.cover_url = cover_url(payload.cover)
    for key in ("title", "description", "author", "shared", "language"):
        setattr(media, key, getattr(payload, key))
    db.commit()
    return {"id": media.id}


@router.put("/media/{media_id}/library")
def put_library(media_id: str, payload: LibraryInput, db: Db, user: Viewer):
    find_media(db, user, media_id)
    entry = add_entry(db, media_id, user.id)
    entry.status, entry.favorite, entry.notes = payload.status, payload.favorite, payload.notes
    db.commit()
    return {"status": entry.status, "favorite": entry.favorite, "notes": entry.notes}


@router.delete("/media/{media_id}/library", status_code=204)
def remove_library(media_id: str, db: Db, user: Viewer):
    db.execute(delete(LibraryEntry).where(LibraryEntry.user_id == user.id, LibraryEntry.media_id == media_id))
    db.commit()


@router.post("/media/{media_id}/releases", status_code=201)
def create_release(media_id: str, payload: ReleaseInput, db: Db, user: Viewer):
    media = find_media(db, user, media_id)
    require_edit(media, user)
    db.execute(select(Media.id).where(Media.id == media.id).with_for_update()).scalar_one()
    release = new_release(db, media, payload)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Diese Folge oder dieses Kapitel ist bereits eingetragen.") from None
    return {"id": release.id}


@router.post("/releases/{release_id}/sources", status_code=201)
def add_source(release_id: str, payload: ExternalInput, db: Db, user: Viewer):
    release = find_release(db, user, release_id, lock=True)
    require_edit(release.media, user)
    if payload.kind in {"embed", "stream"} and release.media.kind not in VIDEO_KINDS:
        raise HTTPException(422, "Ein Videoplayer ist für Anime, Serien und Filme verfügbar.")
    if release.media.kind == "epub":
        raise HTTPException(422, "Lade für dieses Buch eine EPUB-Datei hoch.")
    prefs = settings(db)
    provider, url = authorize_external(payload.url, payload.kind, prefs)
    source = Source(
        release_id=release.id, kind=payload.kind, provider=provider, url=url, language=payload.language,
        label=payload.label or {
            "youtube": "YouTube", "vimeo": "Vimeo", "stream": "Autorisierter Stream",
            "asura": "Asura Scans", "mangadex": "MangaDex", "mangak": "MangaK.io",
            "aniworld": "AniWorld", "serienstream": "SerienStream",
        }.get(provider, "Externer Link"),
    )
    if release.available_at is None:
        release.available_at = now()
    db.add(source)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Der Link ist bereits für dieses Release gespeichert.") from None
    return source_view(source, prefs=prefs)


@router.delete("/sources/{source_id}", status_code=204)
def remove_source(source_id: str, db: Db, user: Viewer):
    source = db.get(Source, source_id)
    if not source:
        raise HTTPException(404, "Quelle nicht gefunden.")
    release = find_release(db, user, source.release_id, lock=True)
    require_edit(release.media, user)
    if not db.scalar(select(Source.id).where(Source.release_id == release.id, Source.id != source.id).limit(1)):
        release.available_at = None
    db.delete(source)
    db.commit()
    if source.storage_key:
        (config.storage / source.storage_key).unlink(missing_ok=True)


@router.get("/releases/{release_id}/progress")
def get_progress(release_id: str, db: Db, user: Viewer):
    find_release(db, user, release_id)
    return progress_view(db.get(Progress, (user.id, release_id)))


@router.put("/releases/{release_id}/progress")
def put_progress(release_id: str, payload: ProgressInput, db: Db, user: Viewer):
    release = find_release(db, user, release_id)
    fields = payload.model_dump(exclude_unset=True, exclude={"revision"})
    if fields.get("finished") is None:
        fields.pop("finished", None)
    if source_id := fields.get("source_id"):
        if not db.scalar(select(Source.id).where(Source.id == source_id, Source.release_id == release.id)):
            raise HTTPException(422, "Die gewählte Quelle gehört zu einer anderen Folge.")
    entry = add_entry(db, release.media_id, user.id)
    if entry.status == "planned" and (fields.get("seconds") or fields.get("cfi") or fields.get("page") is not None or fields.get("finished")):
        entry.status = "watching" if release.media.kind in VIDEO_KINDS else "reading"

    revision = payload.revision
    if revision == 0:
        item = Progress(user_id=user.id, release_id=release.id, revision=1, **fields)
        db.add(item)
    else:
        item = db.scalars(update(Progress).where(
            Progress.user_id == user.id, Progress.release_id == release.id, Progress.revision == revision,
        ).values(**fields, updated_at=now(), revision=revision + 1).returning(Progress)).one_or_none()
        if item is None:
            raise HTTPException(409, "Auf einem anderen Gerät wurde eine neuere Position gespeichert.")
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Auf einem anderen Gerät wurde eine neuere Position gespeichert.") from None
    return progress_view(item)


@router.get("/releases/{release_id}/bookmarks")
def bookmarks(release_id: str, db: Db, user: Viewer):
    find_release(db, user, release_id)
    items = db.scalars(select(Bookmark).where(
        Bookmark.user_id == user.id, Bookmark.release_id == release_id
    ).order_by(Bookmark.created_at.desc()))
    return [{"id": item.id, "label": item.label, "cfi": item.cfi} for item in items]


@router.post("/releases/{release_id}/bookmarks", status_code=201)
def make_bookmark(release_id: str, payload: BookmarkInput, db: Db, user: Viewer):
    release = find_release(db, user, release_id)
    if release.media.kind != "epub":
        raise HTTPException(422, "Lesezeichen stehen im EPUB-Reader zur Verfügung.")
    item = Bookmark(release_id=release_id, user_id=user.id, label=payload.label, cfi=payload.cfi)
    db.add(item)
    db.commit()
    return {"id": item.id, "label": item.label, "cfi": item.cfi}


@router.delete("/bookmarks/{bookmark_id}", status_code=204)
def remove_bookmark(bookmark_id: str, db: Db, user: Viewer):
    db.execute(delete(Bookmark).where(Bookmark.id == bookmark_id, Bookmark.user_id == user.id))
    db.commit()


def new_file(
    release: Release, name: str, temporary: Path, mime: str, size: int, db: Session, *, has_cover: bool = False,
) -> Source:
    suffix = ".mp4" if mime == "video/mp4" else ".epub"
    storage_key = uid() + suffix
    stored = config.storage / storage_key
    source = Source(
        release_id=release.id, kind="upload", provider="local", label="Eigener Upload",
        storage_key=storage_key, mime=mime, original_name=name, file_size=size, has_cover=has_cover,
    )
    if release.available_at is None:
        release.available_at = now()
    temporary.replace(stored)
    try:
        db.add(source)
        db.commit()
    except Exception:
        stored.unlink(missing_ok=True)
        raise
    return source


@router.put("/releases/{release_id}/file", status_code=201)
async def upload_video(
    release_id: str, request: Request, db: Db, user: Viewer,
    filename: str = Query(min_length=1, max_length=400),
):
    release = find_release(db, user, release_id)
    require_edit(release.media, user)
    if release.media.kind not in VIDEO_KINDS:
        raise HTTPException(422, "Dieser Titel unterstützt keine Videodateien.")
    name = file_name(filename)
    temporary = new_temporary()
    try:
        db.rollback()
        size = await receive(request, temporary, config.video_limit)
        video_format(temporary, name)
        db.refresh(user)
        release = find_release(db, user, release_id, lock=True)
        require_edit(release.media, user)
        return source_view(new_file(release, name, temporary, "video/mp4", size, db))
    finally:
        temporary.unlink(missing_ok=True)


@router.post("/uploads/epub", status_code=201)
async def upload_book(
    request: Request, db: Db, user: Viewer, filename: str = Query(min_length=1, max_length=400),
):
    name = file_name(filename)
    if Path(name).suffix.lower() != ".epub":
        raise HTTPException(422, "Wähle eine EPUB-Datei.")
    temporary = new_temporary()
    sanitized = None
    try:
        db.rollback()
        await receive(request, temporary, config.book_limit)
        sanitized = new_temporary()
        metadata = await run_in_threadpool(safe_epub, temporary, sanitized)
        db.refresh(user)
        if user.status != "active":
            raise HTTPException(403, "Dein Account benötigt eine Admin-Freigabe.")
        media = Media(owner_id=user.id, kind="epub", title=metadata.title or Path(name).stem[:240], author=metadata.author)
        db.add(media)
        db.flush()
        release = new_release(db, media, ReleaseInput(number="1", title=media.title[:220]))
        db.add(LibraryEntry(user_id=user.id, media_id=media.id, status="reading"))
        db.flush()
        new_file(
            release, name, sanitized, "application/epub+zip", sanitized.stat().st_size, db,
            has_cover=metadata.cover_path is not None,
        )
        return {"id": media.id, "release_id": release.id}
    finally:
        temporary.unlink(missing_ok=True)
        if sanitized:
            sanitized.unlink(missing_ok=True)


def find_file(db: Session, user: User, source_id: str):
    source = db.scalar(select(Source).join(Release).join(Media).where(
        Source.id == source_id, Source.kind == "upload", usable_media(user)
    ))
    if source is None or not source.storage_key:
        raise HTTPException(404, "Datei nicht gefunden.")
    path = config.storage / source.storage_key
    if not path.is_file():
        raise HTTPException(404, "Datei nicht gefunden.")
    return source, path


@router.api_route("/files/{source_id}", methods=["GET", "HEAD"])
def fetch_file(source_id: str, db: Db, user: Viewer):
    source, path = find_file(db, user, source_id)
    return FileResponse(
        path, media_type=source.mime, filename=source.original_name,
        content_disposition_type="inline", headers={"X-Content-Type-Options": "nosniff"},
    )


@router.get("/files/{source_id}/cover")
def fetch_cover(source_id: str, db: Db, user: Viewer):
    source, path = find_file(db, user, source_id)
    data = book_cover(path) if source.mime == "application/epub+zip" else None
    if not data:
        raise HTTPException(404, "Dieses Buch hat kein Cover.")
    return Response(content=data, media_type="image/jpeg")
