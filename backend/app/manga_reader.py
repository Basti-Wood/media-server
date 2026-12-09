import http.client
import re
import time
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import JSONResponse
from sqlalchemy import select
from starlette.background import BackgroundTask

from . import providers
from .auth import Db, Viewer, attempts, settings
from .catalog import usable_media
from .models import Media, Release, Source
from .public_https import PinnedHTTPS, ProbeError, public_address
from .sources import COMIC_KINDS, https_url, link_url, mangadex_chapter

router = APIRouter(prefix="/api/v1/sources")
IMAGE_MIMES = {"image/jpeg", "image/png", "image/gif", "image/webp", "image/avif"}
MAX_IMAGE_BYTES = 16 * 1024**2
MAX_PAGES = 1000


@dataclass(frozen=True)
class Chapter:
    images: tuple[str, ...]
    groups: tuple[dict, ...]


def chapter_for_source(db: Db, user: Viewer, source_id: str) -> str:
    prefs = settings(db)
    if not prefs.links_enabled or not prefs.mangadex_enabled:
        raise HTTPException(404, "MangaDex ist in den Einstellungen deaktiviert.")
    source = db.scalar(select(Source).join(Release).join(Media).where(
        Source.id == source_id, Media.kind.in_(COMIC_KINDS), usable_media(user),
    ))
    chapter = mangadex_chapter(link_url(source)) if source is not None else None
    if chapter is None:
        raise HTTPException(404, "Für diese Quelle gibt es keine MangaDex-Seiten.")
    return chapter


def image_urls(data: dict) -> tuple[str, ...]:
    parts = https_url(data["baseUrl"])
    host = parts.hostname or ""
    if (
        host != "uploads.mangadex.org" and not host.endswith(".mangadex.network")
        or parts.query or parts.fragment or not re.fullmatch(r"(?:/[A-Za-z0-9._~=-]+)*/?", parts.path)
        or any(segment in {".", ".."} for segment in parts.path.split("/"))
    ):
        raise ValueError("Invalid MangaDex@Home URL")
    chapter = data["chapter"]
    chapter_hash = chapter["hash"]
    if not re.fullmatch(r"[0-9a-f]{32}", chapter_hash, re.I):
        raise ValueError("Invalid MangaDex chapter hash")
    names = chapter["data"]
    if not isinstance(names, list) or not 1 <= len(names) <= MAX_PAGES:
        raise ValueError("Invalid MangaDex page count")
    if not all(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,200}\.(?:jpe?g|png|gif|webp|avif)", name, re.I) for name in names):
        raise ValueError("Invalid MangaDex image names")
    base = f"https://{host}{parts.path.rstrip('/')}"
    return tuple(f"{base}/data/{chapter_hash}/{name}" for name in names)


@lru_cache(maxsize=64)
def load_chapter(chapter_id: str, cache_window: int) -> Chapter:
    try:
        metadata = providers.json_get(f"{providers.MANGADEX}/chapter/{chapter_id}", {"includes[]": "scanlation_group"})["data"]
        attrs = metadata["attributes"]
        if metadata.get("id") != chapter_id or attrs.get("externalUrl") or attrs.get("pages", 0) <= 0:
            raise HTTPException(404, "MangaDex stellt für dieses Kapitel keine eigenen Bilder bereit.")
        groups = providers.manga_groups(metadata)
        if providers.manga_group_blocked(groups):
            raise HTTPException(404, "Dieses Kapitel ist im Reader nicht verfügbar.")
        credits = tuple({"name": str(group.get("attributes", {}).get("name") or "Scanlation-Gruppe")[:160],
                         "url": f"https://mangadex.org/group/{group_id}"}
                        for group in groups if (group_id := providers.valid_uuid(group.get("id"))))
        data = providers.json_get(f"{providers.MANGADEX}/at-home/server/{chapter_id}", {"forcePort443": "true"})
    except httpx.HTTPStatusError as error:
        if error.response.status_code in {404, 410}:
            raise HTTPException(404, "Dieses Kapitel ist bei MangaDex nicht mehr verfügbar.") from None
        raise HTTPException(502, "MangaDex konnte das Kapitel gerade nicht liefern.") from None
    except (httpx.HTTPError, AttributeError, KeyError, TypeError, ValueError):
        raise HTTPException(502, "MangaDex konnte das Kapitel gerade nicht liefern.") from None
    try:
        return Chapter(image_urls(data), credits)
    except (HTTPException, KeyError, TypeError, ValueError):
        raise HTTPException(502, "MangaDex lieferte keine gültigen Kapitelbilder.") from None


def fetch_image(url: str) -> tuple[bytes, str, bool]:
    parts = urlsplit(url)
    host = parts.hostname
    assert host
    connection = PinnedHTTPS(host, public_address(host))
    try:
        connection.request("GET", parts.path, headers=providers.USER_AGENT | {"Accept": "image/*"})
        with connection.getresponse() as response:
            mime = response.headers.get_content_type()
            if response.status != 200 or mime not in IMAGE_MIMES:
                raise ProbeError("Der Bildserver lieferte kein Kapitelbild.")
            deadline = time.monotonic() + 10
            data = bytearray()
            while len(data) <= MAX_IMAGE_BYTES and time.monotonic() < deadline:
                chunk = response.read1(min(65536, MAX_IMAGE_BYTES + 1 - len(data)))
                if not chunk:
                    if data:
                        cached = response.headers.get("X-Cache", "").upper().startswith("HIT")
                        return bytes(data), mime, cached
                    break
                data.extend(chunk)
            raise ProbeError("Das Kapitelbild konnte nicht vollständig geladen werden.")
    finally:
        connection.close()


def report_image(url: str, success: bool, cached: bool, size: int, duration: int):
    try:
        httpx.post("https://api.mangadex.network/report", headers=providers.USER_AGENT, timeout=2, json={
            "url": url, "success": success, "cached": cached, "bytes": size, "duration": duration,
        })
    except httpx.HTTPError:
        pass


@router.get("/{source_id}/manga/pages")
def manifest(source_id: str, db: Db, user: Viewer):
    chapter_id = chapter_for_source(db, user, source_id)
    attempts.check(f"mangadex-reader:{user.id}", 24, 60)
    db.rollback()
    chapter = load_chapter(chapter_id, int(time.monotonic() // 300))
    return {"pages": [f"/api/v1/sources/{source_id}/manga/pages/{index}"
                      for index in range(1, len(chapter.images) + 1)], "groups": chapter.groups}


@router.get("/{source_id}/manga/pages/{page}")
def image(source_id: str, page: int, db: Db, user: Viewer):
    chapter_id = chapter_for_source(db, user, source_id)
    db.rollback()
    chapter = load_chapter(chapter_id, int(time.monotonic() // 300))
    if not 1 <= page <= len(chapter.images):
        raise HTTPException(404, "Diese Kapitelseite gibt es nicht.")
    url = chapter.images[page - 1]
    start = time.monotonic()
    try:
        data, mime, cached = fetch_image(url)
    except (ProbeError, OSError, http.client.HTTPException):
        return JSONResponse({"detail": "Das Kapitelbild konnte nicht geladen werden."}, status_code=502,
                            background=BackgroundTask(report_image, url, False, False, 0, round((time.monotonic() - start) * 1000)))
    return Response(data, media_type=mime, headers={"Cross-Origin-Resource-Policy": "same-origin"},
                    background=BackgroundTask(report_image, url, True, cached, len(data), round((time.monotonic() - start) * 1000)))
