import ipaddress
import re
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit

from fastapi import HTTPException

from .config import config
from .models import Media, Settings, Source

YOUTUBE = "https://www.youtube-nocookie.com"
VIMEO = "https://player.vimeo.com"
COMIC_KINDS = {"manga", "manhwa", "manhua"}
VIDEO_KINDS = {"anime", "series", "film"}


def https_url(value: str):
    value = value.strip()
    try:
        parts = urlsplit(value)
        host = parts.hostname or ""
        if (
            parts.scheme != "https"
            or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.[a-z][a-z0-9-]*", host)
            or parts.username is not None
            or parts.password is not None
            or parts.port not in (443, None)
            or any(ord(character) < 33 or character == "\\" for character in value)
        ):
            raise ValueError()
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if host.endswith((".local", ".internal", ".localhost", ".test")) or (address and not address.is_global):
            raise ValueError()
    except ValueError:
        raise HTTPException(422, "Gib einen öffentlichen HTTPS-Link ein.") from None
    return parts


def cover_url(value: str | None) -> str | None:
    if not value:
        return None
    url = https_url(value)
    allowed_paths = {
        "image.tmdb.org": "/t/p/",
        "uploads.mangadex.org": "/covers/",
        "static.tvmaze.com": "/uploads/images/",
    }
    if not url.path.startswith(allowed_paths.get(url.hostname, "\x00")):
        raise HTTPException(422, "Wähle ein Cover aus TMDB, MangaDex oder TVmaze.")
    return urlunsplit(url)


def link_provider(host: str) -> str:
    domains = {
        "asurascans.com": "asura",
        "asuracomic.net": "asura",
        "mangak.io": "mangak",
        "mangadex.org": "mangadex",
        "aniworld.to": "aniworld",
        "serienstream.to": "serienstream",
    }
    for domain, provider in domains.items():
        if host == domain or host.endswith("." + domain):
            return provider
    return "link"


def youtube_embed(parts) -> str:
    host = parts.hostname
    if host == "youtu.be":
        video_id = parts.path.strip("/")
    elif parts.path in ("/watch", "/watch/"):
        video_id = parse_qs(parts.query).get("v", [""])[0]
    else:
        match = re.fullmatch(r"/(?:embed|shorts|live)/([^/]+)/?", parts.path)
        video_id = match[1] if match else ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise HTTPException(422, "Gib einen YouTube-Videolink ein.")
    return f"{YOUTUBE}/embed/{video_id}"


def vimeo_embed(parts) -> str:
    if parts.hostname == "player.vimeo.com":
        match = re.fullmatch(r"/video/([0-9]{1,14})/?", parts.path)
    else:
        match = re.fullmatch(r"/([0-9]{1,14})(?:/([a-fA-F0-9]{1,32}))?/?", parts.path)
    if not match:
        raise HTTPException(422, "Gib einen Vimeo-Videolink ein.")
    privacy_hash = parse_qs(parts.query).get("h", [""])[0]
    if match.lastindex == 2:
        privacy_hash = match[2]
    suffix = "?" + urlencode({"h": privacy_hash}) if re.fullmatch(r"[a-fA-F0-9]{1,32}", privacy_hash) else ""
    return f"{VIMEO}/video/{match[1]}{suffix}"


def configured_stream(parts) -> bool:
    return f"https://{parts.hostname}" in config.video_origins and parts.path.lower().endswith((".mp4", ".m3u8"))


def authorize_external(value: str, kind: str, prefs: Settings) -> tuple[str, str]:
    parts = https_url(value)
    host = parts.hostname
    if kind == "link" and prefs.links_enabled:
        return link_provider(host), urlunsplit(parts)
    if kind == "embed":
        if prefs.youtube_enabled and host in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtube-nocookie.com"}:
            return "youtube", youtube_embed(parts)
        if prefs.vimeo_enabled and host in {"vimeo.com", "www.vimeo.com", "player.vimeo.com"}:
            return "vimeo", vimeo_embed(parts)
        raise HTTPException(422, "Wähle einen freigegebenen YouTube- oder Vimeo-Player.")
    if kind == "stream" and prefs.streams_enabled:
        if not configured_stream(parts):
            raise HTTPException(422, "Nur MP4 oder HLS von konfigurierten Video-Ursprüngen sind zugelassen.")
        return "stream", urlunsplit(parts)
    raise HTTPException(422, "Diese Quellenart ist in den Einstellungen deaktiviert.")


def source_enabled(source: Source, prefs: Settings) -> bool:
    if source.kind == "upload":
        return True
    if source.kind == "stream":
        return prefs.streams_enabled and f"https://{urlsplit(source.url or '').hostname}" in config.video_origins
    if source.provider == "doodstream":
        return bool(
            prefs.doodstream_enabled
            and config.doodstream_configured
            and source.url
            and source.url.startswith(config.doodstream_embed_origin + "/e/")
        )
    if source.provider == "youtube":
        return prefs.youtube_enabled
    if source.provider == "vimeo":
        return prefs.vimeo_enabled
    return prefs.links_enabled and (source.provider != "mangadex" or prefs.mangadex_enabled)


def link_url(source: Source):
    if source.kind != "link" or not source.url:
        return None
    try:
        return https_url(source.url)
    except HTTPException:
        return None


def inline_page(parts) -> bool:
    return bool(parts and parts.hostname != urlsplit(config.origin).hostname
                and f"https://{parts.hostname}" in config.release_url_origins)


def mangadex_chapter(parts) -> str | None:
    if not parts or parts.hostname not in {"mangadex.org", "www.mangadex.org"}:
        return None
    match = re.fullmatch(r"/chapter/([a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})(?:/[0-9]+)?/?", parts.path, re.I)
    return match[1].lower() if match else None


def ordered_sources(sources: list[Source], media: Media, prefs: Settings) -> list[Source]:
    def rank(source):
        language = int(bool(source.language and source.language != media.language))
        if source.kind == "upload":
            return (0, language, -source.created_at, source.id)
        if media.kind in COMIC_KINDS:
            priority = {"asura": 0, "mangak": 2}.get(source.provider, 1)
            return (1, language, priority, -source.created_at, source.id)
        priority = {"stream": 0, "embed": 1, "link": 2}.get(source.kind, 3)
        return (1, language, priority, -source.created_at, source.id)

    return sorted((source for source in sources if source_enabled(source, prefs)), key=rank)
