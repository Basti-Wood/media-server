import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy.engine import URL


def csv(name: str) -> list[str]:
    return [value.strip() for value in os.getenv(name, "").split(",") if value.strip()]


def stream_origins() -> tuple[str, ...]:
    origins = []
    for value in csv("VIDEO_ORIGINS"):
        parsed = urlsplit(value)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or parsed.path not in ("", "/")
            or parsed.port not in (None, 443)
            or not parsed.hostname.isascii()
            or any(character not in "abcdefghijklmnopqrstuvwxyz0123456789-." for character in parsed.hostname)
        ):
            raise ValueError("VIDEO_ORIGINS muss eine Liste von HTTPS-Ursprüngen sein.")
        origins.append(f"https://{parsed.hostname}")
    return tuple(dict.fromkeys(origins))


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
    video_origins: tuple[str, ...] = stream_origins()
    video_limit: int = int(os.getenv("VIDEO_UPLOAD_MB", "4096")) * 1024 * 1024
    book_limit: int = int(os.getenv("EPUB_UPLOAD_MB", "50")) * 1024 * 1024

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
        if self.book_limit <= 0 or self.video_limit <= 0:
            raise ValueError("Die Upload-Grenzen müssen positiv sein.")

    @property
    def google_enabled(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def secure_cookies(self) -> bool:
        return self.origin.startswith("https://")


config = Config()
