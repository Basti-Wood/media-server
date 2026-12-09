import re
import time
from collections import OrderedDict
from datetime import datetime, timezone
from threading import Lock
from uuid import UUID

import httpx
from fastapi import APIRouter, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .auth import Db, Viewer, settings
from .catalog import LOAD_MEDIA, MediaKind, collections, media_view, release_key, usable_media
from .config import config
from .models import LibraryEntry, Media, Release, Source, now
from .sources import COMIC_KINDS, VIDEO_KINDS

router = APIRouter(prefix="/api/v1")
TMDB = "https://api.themoviedb.org/3"
MANGADEX = "https://api.mangadex.org"
USER_AGENT = {"User-Agent": "BastiMedia/0.1 (personal media library)"}
CACHE: OrderedDict[tuple[str, str], tuple[float, list]] = OrderedDict()
CACHE_LOCK = Lock()


def json_get(url: str, params: dict | None = None, headers: dict | None = None):
    response = httpx.get(url, params=params, timeout=6, headers=USER_AGENT | (headers or {}))
    response.raise_for_status()
    return response.json()


def valid_uuid(value) -> str | None:
    try:
        return str(UUID(str(value)))
    except ValueError:
        return None


def manga_groups(chapter: dict) -> list[dict]:
    return [relation for relation in chapter.get("relationships", []) if relation.get("type") == "scanlation_group"]


def manga_group_blocked(groups: list[dict]) -> bool:
    return any(valid_uuid(group.get("id")) in config.mangadex_blocked_groups for group in groups)


def tmdb_search(query: str) -> list:
    data = json_get(f"{TMDB}/search/multi", {"query": query, "include_adult": "false"},
                    {"Authorization": f"Bearer {config.tmdb_token}"})
    results = []
    for item in data.get("results", [])[:20]:
        media_type = item.get("media_type")
        if media_type not in {"tv", "movie"} or not isinstance(item.get("id"), int):
            continue
        anime = 16 in item.get("genre_ids", []) and item.get("original_language") == "ja"
        kind = "anime" if anime else "film" if media_type == "movie" else "series"
        title = item.get("name" if media_type == "tv" else "title")
        if not title:
            continue
        poster = item.get("poster_path") or ""
        date = item.get("first_air_date" if media_type == "tv" else "release_date") or ""
        results.append({
            "kind": kind, "title": title[:240], "description": str(item.get("overview") or "")[:6000],
            "author": "", "cover": f"https://image.tmdb.org/t/p/w500{poster}" if re.fullmatch(r"/[\w.-]+", poster) else None,
            "provider": "tmdb", "external_id": f"{media_type}:{item['id']}", "year": date[:4],
        })
    return results


def translation(values: dict) -> str:
    return str(values.get("en") or values.get("ja-ro") or next(iter(values.values()), ""))


def manga_item(item: dict) -> dict | None:
    media_id = valid_uuid(item.get("id"))
    attributes = item.get("attributes", {})
    title = translation(attributes.get("title", {}))
    if not media_id or not title:
        return None
    original = attributes.get("originalLanguage")
    kind = "manhwa" if original == "ko" else "manhua" if original in {"zh", "zh-hk"} else "manga"
    cover_name = next((
        relation.get("attributes", {}).get("fileName")
        for relation in item.get("relationships", []) if relation.get("type") == "cover_art"
    ), "")
    return {
        "kind": kind, "title": title[:240], "description": translation(attributes.get("description", {}))[:6000],
        "author": "", "cover": f"https://uploads.mangadex.org/covers/{media_id}/{cover_name}.512.jpg"
        if isinstance(cover_name, str) and re.fullmatch(r"[a-zA-Z0-9._-]+", cover_name) else None,
        "provider": "mangadex", "external_id": media_id, "year": attributes.get("year"),
    }


def mangadex_search(query: str) -> list:
    data = json_get(f"{MANGADEX}/manga", {
        "title": query, "limit": 16, "includes[]": "cover_art",
        "contentRating[]": ["safe", "suggestive"],
    })
    return [result for item in data.get("data", []) if (result := manga_item(item))]


def mangadex_title(manga_id: str) -> dict | None:
    data = json_get(f"{MANGADEX}/manga/{manga_id}", {"includes[]": "cover_art"})
    item = data.get("data", {})
    if item.get("attributes", {}).get("contentRating") not in {"safe", "suggestive"}:
        return None
    title = manga_item(item)
    return title if title and title["external_id"] == manga_id else None


def cached_search(provider: str, query: str, loader) -> list:
    key = (provider, query.casefold())
    with CACHE_LOCK:
        stored = CACHE.get(key)
        if stored and stored[0] > time.monotonic():
            CACHE.move_to_end(key)
            return stored[1]
    result = loader(query)
    with CACHE_LOCK:
        CACHE[key] = (time.monotonic() + 600, result)
        CACHE.move_to_end(key)
        if len(CACHE) > 160:
            CACHE.popitem(last=False)
    return result


@router.get("/search")
def search(db: Db, user: Viewer, q: str = Query(min_length=2, max_length=120), kind: MediaKind | None = None):
    q = q.strip()
    if len(q) < 2:
        return {"local": [], "external": [], "warnings": []}
    titles = select(Media).where(usable_media(user), Media.title.icontains(q, autoescape=True)).options(LOAD_MEDIA)
    if kind:
        titles = titles.where(Media.kind == kind)
    local = list(db.scalars(titles.order_by(Media.title).limit(30)))
    prefs = settings(db)
    entries, positions = collections(db, user, local)
    enabled = []
    if config.tmdb_token and prefs.tmdb_enabled and (not kind or kind in VIDEO_KINDS):
        enabled.append(("TMDB", tmdb_search))
    if prefs.mangadex_enabled and (not kind or kind in COMIC_KINDS):
        enabled.append(("MangaDex", mangadex_search))
    external, warnings = [], []
    known = {(media.provider, media.external_id) for media in local}
    for provider, loader in enabled:
        try:
            external.extend(item for item in cached_search(provider, q, loader) if
                            (not kind or item["kind"] == kind) and (item["provider"], item["external_id"]) not in known)
        except (ValueError, KeyError, TypeError, httpx.HTTPError):
            warnings.append(f"{provider} ist gerade nicht erreichbar.")
    return {
        "local": [media_view(media, user, entries.get(media.id), positions.get(media.id, {}), prefs) for media in local],
        "external": external, "warnings": warnings,
    }


def readable_at(value: str) -> int | None:
    try:
        date = datetime.fromisoformat(value)
        return int(date.timestamp()) if date.tzinfo else None
    except (ValueError, OverflowError, TypeError):
        return None


def download_feed(manga_id: str, language: str, checked_at: int | None) -> list[dict]:
    params = {
        "translatedLanguage[]": language, "limit": 100, "order[readableAt]": "desc",
        "contentRating[]": ["safe", "suggestive"],
    }
    if checked_at is not None:
        lower = datetime.fromtimestamp(max(0, checked_at - 7 * 86400), timezone.utc)
        params["readableAtSince"] = lower.strftime("%Y-%m-%dT%H:%M:%S")
    results = []
    offset = 0
    while offset < 10000:
        if offset:
            time.sleep(0.25)
        page = json_get(f"{MANGADEX}/manga/{manga_id}/feed", params | {
            "offset": offset, "limit": min(100, 10000 - offset),
        })
        records = page["data"]
        total = page["total"]
        if not isinstance(records, list) or not isinstance(total, int) or total < 0:
            raise ValueError("Invalid MangaDex feed")
        results.extend(records)
        offset += len(records)
        if offset >= total:
            return results
        if not records:
            break
    raise ValueError("Incomplete MangaDex feed")


def refresh_manga(db: Session, media_id: str) -> int:
    media = db.get(Media, media_id)
    if media is None or media.provider != "mangadex" or not settings(db).mangadex_enabled:
        return 0
    external = valid_uuid(media.external_id)
    if not external:
        return 0
    checked_at, language = media.provider_checked_at, media.language
    db.rollback()
    received = now()
    data = download_feed(external, language, checked_at)

    media = db.scalar(select(Media).where(Media.id == media_id).with_for_update().options(
        selectinload(Media.releases).selectinload(Release.sources)
    ))
    if (
        media is None or media.provider != "mangadex" or media.external_id != external
        or media.language != language or media.provider_checked_at != checked_at
    ):
        return 0
    existing = {release.key: release for release in media.releases if release.season == 1}
    imported = 0
    for item in reversed(data):
        external_id = valid_uuid(item.get("id"))
        attrs = item.get("attributes", {})
        published = readable_at(attrs.get("readableAt"))
        if (not external_id or not published or published > received or attrs.get("externalUrl")
                or manga_group_blocked(manga_groups(item))):
            continue
        chapter = str(attrs.get("chapter") or attrs.get("title") or "Oneshot")[:90]
        key, order = release_key(chapter, 1_000_000 + len(existing))
        release = existing.get(key)
        if release is None:
            release = Release(
                media_id=media.id, key=key, sort_number=order, season=1, number=chapter,
                title=str(attrs.get("title") or "")[:220],
            )
            db.add(release)
            db.flush()
            existing[key] = release
        if any(source.provider == "mangadex" and source.language == language for source in release.sources):
            continue
        source = Source(
            release=release, kind="link", provider="mangadex", label="MangaDex", language=language,
            url=f"https://mangadex.org/chapter/{external_id}", external_id=f"mangadex:{external_id}",
        )
        db.add(source)
        if release.available_at is None:
            release.available_at = received if checked_at is not None else min(published, media.created_at - 1)
            imported += 1
    media.provider_checked_at = received
    db.commit()
    return imported


def tracked_manga(db: Session):
    return db.scalars(
        select(Media.id).where(
            Media.provider == "mangadex",
            select(LibraryEntry.media_id).where(LibraryEntry.media_id == Media.id).exists(),
        ).order_by(Media.provider_checked_at.asc().nulls_first(), Media.id)
    ).all()
