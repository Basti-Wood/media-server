import logging
import time

import httpx

from . import doodstream, release_templates, title_links
from .auth import settings
from .db import SessionLocal
from .models import DoodStreamBinding, TVmazeBinding, now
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
        prefs.refresh_message = "Medienquellen werden geprüft."
        doodstream_ids = doodstream.active_for(db)
        ids = tracked_manga(db) if prefs.mangadex_enabled else []
        maze_ids = title_links.tracked_tvmaze(db) if prefs.tvmaze_enabled else []
    episodes, imported, failures = 0, 0, 0
    for media_id in doodstream_ids:
        with SessionLocal() as db:
            try:
                episodes += doodstream.refresh(db, media_id)
            except doodstream.DoodStreamError as error:
                failures += 1
                db.rollback()
                binding = db.get(DoodStreamBinding, media_id)
                if binding is not None:
                    binding.sync_error = str(error)[:180]
                    db.commit()
                logging.warning("DoodStream-Aktualisierung für einen Ordner fehlgeschlagen.")
    for media_id in ids:
        with SessionLocal() as db:
            try:
                imported += refresh_manga(db, media_id)
            except (httpx.HTTPError, ValueError, TypeError, KeyError):
                failures += 1
                logging.warning("MangaDex-Aktualisierung für ein Werk fehlgeschlagen.")
        time.sleep(0.25)
    scheduled = 0
    for media_id in maze_ids:
        with SessionLocal() as db:
            try:
                scheduled += title_links.refresh_tvmaze(db, media_id)
            except (httpx.HTTPError, ValueError, TypeError, KeyError):
                failures += 1
                db.rollback()
                binding = db.get(TVmazeBinding, media_id)
                if binding is not None:
                    binding.sync_error = "TVmaze konnte die Folgenliste nicht aktualisieren."
                    db.commit()
                logging.warning("TVmaze-Aktualisierung für eine Serie fehlgeschlagen.")
        time.sleep(0.5)
    with SessionLocal.begin() as db:
        result = f"{len(ids)} MangaDex-Titel · {imported} neue Kapitel"
        if doodstream_ids:
            result += f" · {len(doodstream_ids)} DoodStream-Ordner · {episodes} neue Folgen"
        if maze_ids:
            result += f" · {scheduled} neue TVmaze-Folgen im Plan"
        if failures:
            result += f" · {failures} Abrufe fehlgeschlagen"
        settings(db).refresh_message = result[:180]


def main():
    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            with SessionLocal() as db:
                release_templates.check_due(db)
        except Exception:
            logging.exception("URL-Vorlage konnte nicht abgeglichen werden.")
        try:
            refresh_if_due()
        except Exception:
            logging.exception("Aktualisierung wird beim nächsten Durchlauf erneut versucht.")
        time.sleep(10)


if __name__ == "__main__":
    main()
