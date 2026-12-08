import http.client
import ipaddress
import re
import socket
import ssl
import time
from dataclasses import dataclass
from datetime import datetime, time as wall_time, timedelta
from urllib.parse import quote, unquote, urljoin, urlsplit
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import Admin, Db, attempts, settings
from .catalog import LOAD_MEDIA, Payload, find_media, require_edit
from .config import config
from .models import Media, Release, ReleaseTemplate, Source, now
from .sources import COMIC_KINDS, https_url

router = APIRouter(prefix="/api/v1/media")
TIME_ZONE = "Europe/Luxembourg"
TOKENS = re.compile(r"\{(season|staffel|folge|episode|chapter|kapitel)(?::0([2-6])d)?\}")
TOKEN_ALIASES = {"staffel": "season", "episode": "folge", "kapitel": "chapter"}
SERIES_KINDS = {"anime", "series"}
REDIRECTS = {301, 302, 303, 307, 308}
REQUESTS_PER_BATCH = 24
REQUESTS_PER_DAY = 600


class ProbeError(Exception):
    pass


@dataclass(frozen=True)
class Pattern:
    origin: str
    target: str
    tokens: frozenset[str]

    def render(self, season: int, number: int) -> str:
        values = {"season": season, "folge": number, "chapter": number}
        return TOKENS.sub(
            lambda match: str(values[TOKEN_ALIASES.get(match[1], match[1])]).zfill(int(match[2] or 0)), self.target,
        )


def parse_pattern(value: str, kind: str) -> Pattern:
    parts = https_url(value)
    origin = f"https://{parts.hostname}"
    if parts.hostname == urlsplit(config.origin).hostname:
        raise HTTPException(422, "Verwende einen externen HTTPS-Ursprung für die Medienquelle.")
    if origin not in config.release_url_origins:
        raise HTTPException(422, f"Trage {origin} für automatische Abgleiche in RELEASE_URL_ORIGINS ein.")
    target = parts.path or "/"
    if parts.query:
        target += "?" + parts.query
    tokens = frozenset(TOKEN_ALIASES.get(match[1], match[1]) for match in TOKENS.finditer(target))
    supported = kind in COMIC_KINDS and tokens == {"chapter"} or (
        kind in SERIES_KINDS and tokens in ({"folge"}, {"season", "folge"})
    )
    static_target = TOKENS.sub("", target)
    if (
        not supported or parts.fragment or "{" in static_target or "}" in static_target
        or re.search(r"%(?![0-9A-Fa-f]{2})", target)
    ):
        raise HTTPException(422, "Verwende {chapter} für Kapitel oder {folge} mit optionalem {season} für Serien.")
    if parts.path.startswith("//"):
        raise HTTPException(422, "Gib einen kanonischen HTTPS-Pfad für die Folgen oder Kapitel ein.")
    for segment in parts.path.split("/"):
        decoded = unquote(segment)
        if decoded in {".", ".."} or "/" in decoded or "\\" in decoded or any(ord(char) < 32 for char in decoded):
            raise HTTPException(422, "Gib einen kanonischen HTTPS-Pfad für die Folgen oder Kapitel ein.")
    for pair in parts.query.split("&") if parts.query else ():
        name, _, _ = pair.partition("=")
        if not name or "{" in name or "}" in name or any(ord(char) < 32 for char in unquote(pair)):
            raise HTTPException(422, "Setze Platzhalter im Wert, etwa ?episode={folge}.")
    target = quote(target, safe="/?%{}:@!$&'()*+,;=~-._")
    if len(origin + target) > 1800:
        raise HTTPException(422, "Die normalisierte URL-Vorlage ist zu lang.")
    return Pattern(origin, target, tokens)


def public_address(host: str) -> str:
    try:
        records = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        addresses = [ipaddress.ip_address(record[4][0]) for record in records]
    except (OSError, ValueError):
        raise ProbeError("Der freigegebene Host konnte nicht aufgelöst werden.") from None
    if not addresses or any(not address.is_global or address.is_multicast for address in addresses):
        raise ProbeError("Für den Abgleich wird eine öffentliche HTTPS-Adresse benötigt.")
    return str(addresses[0])


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host: str, address: str):
        super().__init__(host, timeout=5)
        self.address = address

    def connect(self):
        # Connect to the checked address, and validate TLS for the original hostname.
        connection = socket.create_connection((self.address, 443), self.timeout)
        try:
            self.sock = ssl.create_default_context().wrap_socket(connection, server_hostname=self.host)
        except Exception:
            connection.close()
            raise


def request_status(host: str, address: str, target: str) -> tuple[int, str | None]:
    connection = PinnedHTTPS(host, address)
    try:
        connection.request("GET", target, headers={"User-Agent": "BastiMedia release checks", "Accept": "text/html,*/*;q=0.1"})
        response = connection.getresponse()
        try:
            return response.status, response.getheader("Location")
        finally:
            response.close()
    except (OSError, http.client.HTTPException):
        raise ProbeError("Die Quelle konnte nicht abgefragt werden.") from None
    finally:
        connection.close()


def page_exists(host: str, address: str, target: str) -> bool:
    status, location = request_status(host, address, target)
    if status in REDIRECTS and location:
        try:
            old = urlsplit(target)
            new = urlsplit(urljoin(f"https://{host}{target}", location))
        except ValueError:
            raise ProbeError("Die Quelle lieferte eine ungültige Weiterleitung.") from None
        if (new.scheme == "https" and new.netloc == host and new.path and new.query == old.query and not new.fragment
                and (new.path == old.path + "/" or old.path == new.path + "/")):
            canonical_target = new.path + ("?" + new.query if new.query else "")
            time.sleep(0.5)
            status, _ = request_status(host, address, canonical_target)
    if status in REDIRECTS:
        raise ProbeError("Die Quelle leitet weiter. Verwende die endgültige Folgen- oder Kapiteladresse in der Vorlage.")
    if status in {200, 206}:
        return True
    if status in {404, 410}:
        return False
    raise ProbeError(f"Die Quelle antwortete mit HTTP {status}. Der Abgleich wird am gleichen Eintrag fortgesetzt.")


def next_daily(minute: int, stamp: int) -> int:
    zone = ZoneInfo(TIME_ZONE)
    day = datetime.fromtimestamp(stamp, zone).date()
    hour, minutes = divmod(minute, 60)
    scheduled = datetime.combine(day, wall_time(hour, minutes), zone)
    if scheduled.timestamp() <= stamp:
        scheduled = datetime.combine(day + timedelta(days=1), wall_time(hour, minutes), zone)
    return int(scheduled.timestamp())


@dataclass(frozen=True)
class FoundPage:
    season: int
    number: int
    url: str


@dataclass
class Batch:
    next_season: int
    next_number: int
    pages: list[FoundPage]
    end_found: bool = False
    error: str | None = None
    requests: int = 0


def scan_batch(pattern: Pattern, season: int, number: int, limit: int) -> Batch:
    result = Batch(season, number, [])
    host = urlsplit(pattern.origin).hostname
    assert host
    if limit <= 0:
        return result
    try:
        address = public_address(host)
        def check(season: int, number: int) -> str | None:
            if result.requests:
                time.sleep(0.5)
            result.requests += 1
            path = pattern.render(season, number)
            return pattern.origin + path if page_exists(host, address, path) else None

        while result.requests < limit:
            season, number = result.next_season, result.next_number
            if url := check(season, number):
                result.pages.append(FoundPage(season, number, url))
                result.next_number += 1
                continue
            if "season" in pattern.tokens and season < 999:
                if result.requests == limit:
                    break
                if url := check(season + 1, 1):
                    result.pages.append(FoundPage(season + 1, 1, url))
                    result.next_season, result.next_number = season + 1, 2
                    continue
            result.end_found = True
            break
    except ProbeError as error:
        result.error = str(error)
    return result


def add_pages(db: Session, media: Media, pages: list[FoundPage], initial: bool, stamp: int):
    known = {(release.season, release.key): release for release in media.releases}
    for page in pages:
        number = str(page.number)
        position = (page.season, number)
        release = known.get(position)
        if release is None:
            release = Release(media=media, season=page.season, number=number, key=number, sort_number=page.number)
            db.add(release)
            known[position] = release
        if not any(item.url == page.url for item in release.sources):
            db.add(Source(
                release=release, kind="link", provider="template", label="Automatischer Link", url=page.url,
                language=media.language,
            ))
        if release.available_at is None:
            release.available_at = min(stamp, media.created_at - 1) if initial else stamp


def check_due(db: Session) -> None:
    if not config.release_url_origins or not settings(db).links_enabled:
        return
    row = db.scalar(select(ReleaseTemplate).where(
        ReleaseTemplate.active.is_(True), ReleaseTemplate.next_check_at <= now(),
    ).order_by(ReleaseTemplate.next_check_at, ReleaseTemplate.media_id).limit(1))
    if row is None:
        return
    media = db.get(Media, row.media_id)
    if media is None:
        return
    media_id, version = row.media_id, row.revision
    value, kind = row.pattern, media.kind
    season, number = row.next_season, row.next_number
    day = datetime.fromtimestamp(now(), ZoneInfo(TIME_ZONE)).date().isoformat()
    already_checked = row.probe_count if row.probe_day == day else 0
    limit = min(REQUESTS_PER_BATCH, REQUESTS_PER_DAY - already_checked)
    db.rollback()
    try:
        batch = scan_batch(parse_pattern(value, kind), season, number, limit)
    except HTTPException as error:
        batch = Batch(season, number, [], error=error.detail)

    media = db.scalar(select(Media).where(Media.id == media_id).options(LOAD_MEDIA).with_for_update())
    row = db.get(ReleaseTemplate, media_id, with_for_update=True, populate_existing=True)
    if media is None or row is None or row.revision != version or not settings(db).links_enabled:
        return
    stamp = now()
    add_pages(db, media, batch.pages, not row.initial_complete, stamp)
    row.next_season, row.next_number = batch.next_season, batch.next_number
    row.last_checked_at = stamp
    row.initial_complete = row.initial_complete or batch.end_found
    row.sync_error = batch.error
    row.probe_day, row.probe_count = day, already_checked + batch.requests
    wait_for_daily = batch.end_found or batch.error or row.probe_count >= REQUESTS_PER_DAY
    row.next_check_at = next_daily(row.daily_minute, stamp) if wait_for_daily else stamp
    row.revision += 1
    db.commit()


class TemplateTarget(Payload):
    pattern: str = Field(min_length=10, max_length=1800)
    start_season: int = Field(default=1, ge=0, le=999)
    start_number: int = Field(default=1, ge=0, le=999999)


class TemplateInput(TemplateTarget):
    daily_time: str = Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    active: bool = True


def template_view(row: ReleaseTemplate) -> dict:
    hour, minute = divmod(row.daily_minute, 60)
    return {
        "pattern": row.pattern, "daily_time": f"{hour:02}:{minute:02}", "timezone": TIME_ZONE,
        "start_season": row.start_season, "start_number": row.start_number,
        "next_season": row.next_season, "next_number": row.next_number,
        "active": row.active, "initial_complete": row.initial_complete, "next_check_at": row.next_check_at,
        "last_checked_at": row.last_checked_at, "error": row.sync_error,
    }


@router.get("/{media_id}/release-template")
def get_template(media_id: str, db: Db, user: Admin):
    require_edit(find_media(db, user, media_id), user)
    row = db.get(ReleaseTemplate, media_id)
    return template_view(row) if row else None


@router.post("/{media_id}/release-template/preview")
def preview_template(media_id: str, payload: TemplateTarget, db: Db, user: Admin):
    media = find_media(db, user, media_id)
    require_edit(media, user)
    pattern = parse_pattern(payload.pattern, media.kind)
    if not settings(db).links_enabled:
        raise HTTPException(422, "Aktiviere externe Folgen- und Kapitellinks in den Einstellungen.")
    attempts.check(f"template:{user.id}", 8, 60)
    db.rollback()
    target = pattern.render(payload.start_season, payload.start_number)
    host = urlsplit(pattern.origin).hostname
    assert host
    url = pattern.origin + target
    try:
        exists = page_exists(host, public_address(host), target)
    except ProbeError as error:
        return {"url": url, "status": "error", "error": str(error)}
    return {"url": url, "status": "found" if exists else "missing", "error": None}


@router.post("/{media_id}/release-template/check", status_code=202)
def request_template_check(media_id: str, db: Db, user: Admin):
    media = find_media(db, user, media_id)
    require_edit(media, user)
    row = db.get(ReleaseTemplate, media_id, with_for_update=True)
    if row is None:
        raise HTTPException(404, "Speichere zuerst eine URL-Vorlage.")
    if not row.active or not settings(db).links_enabled:
        raise HTTPException(409, "Aktiviere die URL-Vorlage und externe Folgen- und Kapitellinks.")
    parse_pattern(row.pattern, media.kind)
    stamp = now()
    day = datetime.fromtimestamp(stamp, ZoneInfo(TIME_ZONE)).date().isoformat()
    if row.probe_day == day and row.probe_count >= REQUESTS_PER_DAY:
        raise HTTPException(409, "Das heutige Prüflimit ist erreicht.")
    if row.next_check_at > stamp:
        row.next_check_at, row.sync_error = stamp, None
        row.revision += 1
        db.commit()
    return template_view(row)


@router.put("/{media_id}/release-template")
def save_template(media_id: str, payload: TemplateInput, db: Db, user: Admin):
    media = find_media(db, user, media_id)
    require_edit(media, user)
    pattern = parse_pattern(payload.pattern, media.kind)
    value = pattern.origin + pattern.target
    if not settings(db).links_enabled and payload.active:
        raise HTTPException(422, "Aktiviere externe Folgen- und Kapitellinks in den Einstellungen.")
    db.execute(select(Media.id).where(Media.id == media.id).with_for_update()).scalar_one()
    row = db.get(ReleaseTemplate, media.id)
    season = 1 if "chapter" in pattern.tokens else payload.start_season
    if row is None:
        row = ReleaseTemplate(media_id=media.id, revision=0)
        db.add(row)
    if (row.pattern, row.start_season, row.start_number) != (value, season, payload.start_number):
        row.next_season, row.next_number = season, payload.start_number
        row.initial_complete = False
        row.last_checked_at = None
    hour, minute = map(int, payload.daily_time.split(":"))
    row.pattern, row.daily_minute = value, 60 * hour + minute
    row.start_season, row.start_number = season, payload.start_number
    row.active, row.sync_error, row.next_check_at = payload.active, None, now()
    row.revision += 1
    db.commit()
    return template_view(row)
