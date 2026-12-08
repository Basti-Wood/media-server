import re
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException
from lxml import html
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import providers
from .auth import Db, Viewer, settings
from .catalog import LOAD_MEDIA, Payload, add_entry, find_media, require_edit, usable_media
from .models import LibraryEntry, Media, Release, TVmazeBinding, User, now
from .sources import COMIC_KINDS, cover_url, https_url

router = APIRouter(prefix="/api/v1")
TVMAZE = "https://api.tvmaze.com"
SERIES = {"series", "anime"}


@dataclass(frozen=True)
class TitleLink:
    provider: Literal["mangadex", "tvmaze"]
    external_id: str
    label: str


def parse_title_link(value: str) -> TitleLink:
    url = https_url(value)
    if url.hostname in {"mangadex.org", "www.mangadex.org"}:
        match = re.fullmatch(r"/title/([a-fA-F0-9-]{36})(?:/[^/]+)?/?", url.path)
        if match and (manga_id := providers.valid_uuid(match[1])):
            return TitleLink("mangadex", manga_id, "MangaDex")
    if url.hostname in {"tvmaze.com", "www.tvmaze.com"}:
        match = re.fullmatch(r"/shows/([1-9][0-9]{0,8})(?:/[^/]+)?/?", url.path)
        if match:
            return TitleLink("tvmaze", match[1], "TVmaze")
    raise HTTPException(422, "Füge eine Titelseite von MangaDex oder eine Serienseite von TVmaze ein.")


def tvmaze_title(show_id: str) -> dict | None:
    item = providers.json_get(f"{TVMAZE}/shows/{show_id}")
    title = item.get("name")
    if str(item.get("id")) != show_id or not isinstance(title, str) or not title.strip():
        return None
    summary = str(item.get("summary") or "")
    description = html.fragment_fromstring(summary, create_parent=True).text_content() if summary.strip() else ""
    poster = (item.get("image") or {}).get("medium")
    cover = poster if isinstance(poster, str) and poster.startswith("https://static.tvmaze.com/uploads/images/") else None
    return {
        "title": title.strip()[:240], "description": description[:6000], "cover": cover,
        "kind": "anime" if item.get("type") == "Animation" and item.get("language") == "Japanese" else "series",
    }


def bound_title(db: Session, target: TitleLink, user: User, owner_id: str | None = None) -> Media | None:
    query = select(Media)
    if target.provider == "mangadex":
        query = query.where(Media.provider == "mangadex", Media.external_id == target.external_id)
    else:
        query = query.join(TVmazeBinding).where(TVmazeBinding.show_id == int(target.external_id))
    if owner_id is None:
        query = query.where(usable_media(user)).order_by((Media.owner_id == user.id).desc(), Media.id)
    else:
        query = query.where(Media.owner_id == owner_id).order_by(Media.id)
    return db.scalar(query.limit(1))


def target_media(db: Session, target: TitleLink, user: User, media_id: str | None) -> Media | None:
    if media_id is None:
        return None
    media = find_media(db, user, media_id)
    require_edit(media, user)
    kinds = COMIC_KINDS if target.provider == "mangadex" else SERIES
    if media.kind not in kinds:
        raise HTTPException(422, f"{target.label} passt nicht zu dieser Medienart.")
    if target.provider == "mangadex":
        if media.provider and (media.provider, media.external_id) != ("mangadex", target.external_id):
            raise HTTPException(409, "Für diesen Titel ist bereits eine andere Katalog-ID gespeichert.")
    else:
        schedule = db.get(TVmazeBinding, media.id)
        if schedule and schedule.show_id != int(target.external_id):
            raise HTTPException(409, "Dieser Titel ist bereits mit einer anderen TVmaze-Serie verbunden.")
    return media


def require_provider(db: Session, target: TitleLink):
    prefs = settings(db)
    if not getattr(prefs, f"{target.provider}_enabled"):
        raise HTTPException(422, f"{target.label} ist in den Einstellungen deaktiviert.")
    return prefs


class ImportTitle(Payload):
    url: str = Field(min_length=10, max_length=1800)
    media_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")
    language: str | None = Field(default=None, pattern=r"^[a-z]{2,3}(-[a-z]{2,8})?$")


@router.post("/title-links", status_code=202)
def link_title(payload: ImportTitle, db: Db, user: Viewer):
    target = parse_title_link(payload.url)
    require_provider(db, target)
    media = target_media(db, target, user, payload.media_id)
    owner = media.owner_id if media else None
    existing = bound_title(db, target, user, owner)
    if existing is None:
        db.rollback()
        try:
            load = providers.mangadex_title if target.provider == "mangadex" else tvmaze_title
            metadata = load(target.external_id)
        except httpx.HTTPStatusError as error:
            if error.response.status_code == 404:
                raise HTTPException(404, "Titel beim Anbieter nicht gefunden.") from None
            raise HTTPException(502, f"{target.label} konnte den Titel gerade nicht liefern.") from None
        except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
            raise HTTPException(502, f"{target.label} konnte den Titel gerade nicht liefern.") from None
        if metadata is None:
            raise HTTPException(422, f"{target.label} liefert keinen importierbaren Titel.")
    else:
        metadata = None

    user_id = user.id
    db.execute(select(User.id).where(User.id == (owner or user_id)).with_for_update()).scalar_one()
    db.refresh(user)
    if user.status != "active":
        raise HTTPException(403, "Dein Account benötigt eine Admin-Freigabe.")
    prefs = require_provider(db, target)
    media = target_media(db, target, user, payload.media_id)
    existing = bound_title(db, target, user, owner)
    if media is not None and existing is not None and existing.id != media.id:
        raise HTTPException(409, "Dieser Link ist schon mit einem anderen Titel verbunden.")

    try:
        if existing is not None:
            media = existing
        else:
            if media is None:
                if metadata is None:
                    raise HTTPException(409, "Die Zuordnung hat sich geändert. Füge den Link erneut ein.")
                media = Media(
                    owner_id=user_id, title=metadata["title"], kind=metadata["kind"],
                    description=metadata["description"], cover_url=cover_url(metadata["cover"]),
                    provider=target.provider, external_id=target.external_id, language=payload.language or "en",
                )
                db.add(media)
                db.flush()
            if target.provider == "mangadex":
                media.provider, media.external_id = target.provider, target.external_id
                media.language = payload.language or media.language
                media.provider_checked_at = None
            else:
                db.add(TVmazeBinding(media_id=media.id, show_id=int(target.external_id)))
        add_entry(db, media.id, user_id)
        prefs.refresh_requested_at = now()
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Der Link ist bereits mit einem Titel verbunden.") from None
    return {"id": media.id}


@dataclass(frozen=True)
class ScheduledEpisode:
    id: int
    season: int
    number: int | None
    title: str
    date: int | None


def schedule_date(item: dict) -> int | None:
    if stamp := providers.readable_at(item.get("airstamp")):
        return stamp
    if value := item.get("airdate"):
        try:
            return int(datetime.combine(date.fromisoformat(value), time(12), timezone.utc).timestamp())
        except (ValueError, TypeError, OverflowError):
            pass
    return None


def tvmaze_episodes(show_id: int) -> list[ScheduledEpisode]:
    entries = providers.json_get(f"{TVMAZE}/shows/{show_id}/episodes", {"specials": 1})
    if not isinstance(entries, list):
        raise ValueError("Invalid TVmaze episode list")
    result = []
    for item in entries:
        episode_id, season, number = item["id"], item.get("season") or 0, item.get("number")
        if type(episode_id) is not int or type(season) is not int or number is not None and type(number) is not int:
            raise ValueError("Invalid TVmaze episode")
        result.append(ScheduledEpisode(
            episode_id, season, number, str(item.get("name") or "")[:220], schedule_date(item),
        ))
    return result


def tracked_tvmaze(db: Session) -> list[str]:
    return list(db.scalars(select(TVmazeBinding.media_id).where(
        select(LibraryEntry.media_id).where(LibraryEntry.media_id == TVmazeBinding.media_id).exists(),
    ).order_by(TVmazeBinding.last_synced_at.asc().nulls_first(), TVmazeBinding.media_id)))


def refresh_tvmaze(db: Session, media_id: str) -> int:
    binding = db.get(TVmazeBinding, media_id)
    if not binding or not settings(db).tvmaze_enabled:
        return 0
    show_id = binding.show_id
    db.rollback()
    episodes = tvmaze_episodes(show_id)
    media = db.scalar(select(Media).where(Media.id == media_id).options(LOAD_MEDIA).with_for_update())
    binding = db.get(TVmazeBinding, media_id)
    if media is None or binding is None or binding.show_id != show_id or not settings(db).tvmaze_enabled:
        return 0
    known = {(release.season, release.key): release for release in media.releases}
    created = 0
    for episode in episodes:
        special = episode.number is None
        key = f"tvmaze:{episode.id}" if special else str(episode.number)
        position = (episode.season, key)
        release = known.get(position)
        if release is None:
            release = Release(
                media=media, season=episode.season, key=key, number="Special" if special else key,
                sort_number=1_000_000 + episode.id if special else episode.number, title=episode.title,
            )
            known[position] = release
            db.add(release)
            created += 1
        if not release.title:
            release.title = episode.title
        if episode.date is not None:
            release.announced_at = episode.date
    binding.last_synced_at, binding.sync_error = now(), None
    db.commit()
    return created
