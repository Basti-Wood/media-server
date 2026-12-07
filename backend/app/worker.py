import logging
import time

import httpx

from .auth import settings
from .db import SessionLocal
from .models import now
from .providers import refresh_manga, tracked_manga


def refresh_if_due():
    with SessionLocal.begin() as db:
        prefs = settings(db)
        started = now()
        due = prefs.last_refresh is None or prefs.last_refresh + prefs.update_minutes * 60 <= started
        if not prefs.refresh_requested_at and not due:
            return
        prefs.refresh_requested_at = None
        prefs.last_refresh = started
        prefs.refresh_message = "Kapitel werden geprüft."
        ids = tracked_manga(db) if prefs.mangadex_enabled else []
    imported, failures = 0, 0
    for media_id in ids:
        with SessionLocal() as db:
            try:
                imported += refresh_manga(db, media_id)
            except (httpx.HTTPError, ValueError, TypeError, KeyError):
                failures += 1
                logging.warning("MangaDex-Aktualisierung für ein Werk fehlgeschlagen.")
        time.sleep(0.25)
    with SessionLocal.begin() as db:
        result = f"{len(ids)} Titel geprüft · {imported} neue Kapitel"
        if failures:
            result += f" · {failures} Abrufe fehlgeschlagen"
        settings(db).refresh_message = result


def main():
    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            refresh_if_due()
        except Exception:
            logging.exception("Aktualisierung wird beim nächsten Durchlauf erneut versucht.")
        time.sleep(10)


if __name__ == "__main__":
    main()
