import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy.engine import URL


def csv(name: str) -> list[str]:
    return [value.strip() for value in os.getenv(name, "").split(",") if value.strip()]


def https_origin(value: str, variable: str) -> str:
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or parsed.path not in ("", "/")
        or parsed.port not in (None, 443)
        or not parsed.hostname.isascii()
        or any(character not in "abcdefghijklmnopqrstuvwxyz0123456789-." for character in parsed.hostname)
    ):
        raise ValueError(f"{variable} erwartet einen HTTPS-Ursprung.")
    return f"https://{parsed.hostname}"


def origins(variable: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(https_origin(value, variable) for value in csv(variable)))


def doodstream_origin() -> str:
    value = os.getenv("DOODSTREAM_EMBED_ORIGIN", "").strip()
    return https_origin(value, "DOODSTREAM_EMBED_ORIGIN") if value else ""


def database_url() -> str | URL:
    direct = os.getenv("DATABASE_URL")
    if direct:
        return direct
    if host := os.getenv("DB_HOST"):
        return URL.create(
            "postgresql+psycopg",
            username=os.getenv("DB_USER", "bastimedia"),
            password=os.environ["DB_PASSWORD"],
            host=host,
            database=os.getenv("DB_NAME", "bastimedia"),
        )
    return "sqlite+pysqlite:///./bastimedia.sqlite"


@dataclass(frozen=True)
class Config:
    origin: str = os.getenv("APP_ORIGIN", "http://localhost:3000").rstrip("/")
    database: str | URL = database_url()
    storage: Path = Path(os.getenv("MEDIA_STORAGE", "./data")).resolve()
    google_client_id: str = os.getenv("GOOGLE_CLIENT_ID", "")
    google_client_secret: str = os.getenv("GOOGLE_CLIENT_SECRET", "")
    tmdb_token: str = os.getenv("TMDB_READ_TOKEN", "")
    doodstream_api_key: str = field(default_factory=lambda: os.getenv("DOODSTREAM_API_KEY", "").strip(), repr=False)
    doodstream_embed_origin: str = field(default_factory=doodstream_origin)
    video_origins: tuple[str, ...] = origins("VIDEO_ORIGINS")
    release_url_origins: tuple[str, ...] = origins("RELEASE_URL_ORIGINS")
    mangadex_blocked_groups: frozenset[str] = frozenset(value.lower() for value in csv("MANGADEX_BLOCKED_GROUPS"))
    video_limit: int = int(os.getenv("VIDEO_UPLOAD_MB", "4096")) * 1024 * 1024
    book_limit: int = int(os.getenv("EPUB_UPLOAD_MB", "500")) * 1024 * 1024

    def __post_init__(self):
        origin = urlsplit(self.origin)
        development = origin.scheme == "http" and origin.hostname in {"localhost", "127.0.0.1", "testserver"}
        if (
            (origin.scheme != "https" and not development)
            or not origin.hostname
            or origin.path
            or origin.query
            or origin.fragment
            or origin.username
            or origin.password
        ):
            raise ValueError("APP_ORIGIN muss der HTTPS-Ursprung der App sein.")
        if self.doodstream_embed_origin and urlsplit(self.doodstream_embed_origin).hostname == origin.hostname:
            raise ValueError("DOODSTREAM_EMBED_ORIGIN muss auf den externen DoodStream-Player zeigen.")
        if self.book_limit <= 0 or self.video_limit <= 0:
            raise ValueError("Die Upload-Grenzen müssen positiv sein.")

    @property
    def google_enabled(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def doodstream_configured(self) -> bool:
        return bool(self.doodstream_api_key and self.doodstream_embed_origin)

    @property
    def secure_cookies(self) -> bool:
        return self.origin.startswith("https://")


config = Config()
