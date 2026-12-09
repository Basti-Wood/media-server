import io
import os
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import delete, select
from sqlalchemy.engine import make_url

test_home = TemporaryDirectory(prefix="bastimedia-tests-")
test_db = os.getenv("BASTIMEDIA_TEST_DATABASE_URL") or f"sqlite+pysqlite:///{test_home.name}/test.sqlite"
if os.getenv("BASTIMEDIA_TEST_DATABASE_URL") and make_url(test_db).database != "bastimedia_test":
    raise ValueError("Für PostgreSQL-Tests eine separate Datenbank namens bastimedia_test verwenden.")
os.environ.update(
    DATABASE_URL=test_db,
    APP_ORIGIN="http://testserver",
    MEDIA_STORAGE=test_home.name + "/media",
    VIDEO_ORIGINS="https://video.example.com",
    RELEASE_URL_ORIGINS="https://series.example.com",
    DOODSTREAM_API_KEY="fixture-only-api-key",
    DOODSTREAM_EMBED_ORIGIN="https://player.example.com",
)

from app import admin, auth, doodstream, manga_reader, providers, release_templates, title_links, worker
from app.db import Base, SessionLocal
from app.main import app
from app.models import DoodStreamBinding, Media, MediaCover, Progress, Release, ReleaseTemplate, Settings, Source, User, now

HEADER = {"X-BastiMedia-Client": "web"}
BASE_URL = "/api/v1"
PASSWORD = "local-test-password-only"
MEDIA_ID = "b4383bb7-0e61-4d02-90a1-60337ad80f4e"


def epub_bytes() -> bytes:
    output = io.BytesIO()
    container = b"""<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0">
    <rootfiles><rootfile full-path="OEBPS/book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>"""
    opf = b"""<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">
    <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
      <dc:title>Die Nachricht</dc:title><dc:creator>BastiMedia Tests</dc:creator><dc:language>de</dc:language>
      <dc:identifier id="id">urn:example:bastimedia-test</dc:identifier>
      <meta property="dcterms:modified">2026-01-01T00:00:00Z</meta>
    </metadata><manifest>
      <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
      <item id="s1" href="part1.xhtml" media-type="application/xhtml+xml"/>
      <item id="s2" href="part2.xhtml" media-type="application/xhtml+xml"/>
    </manifest><spine><itemref idref="s1"/><itemref idref="s2"/></spine></package>"""
    nav = b"""<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
    <head><title>Inhalt</title></head><body><nav epub:type="toc" id="toc"><ol>
      <li><a href="part1.xhtml">Kapitel eins</a></li><li><a href="part2.xhtml">Kapitel zwei</a></li>
    </ol></nav></body></html>"""
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as book:
        book.writestr("mimetype", "application/epub+zip", compress_type=0)
        book.writestr("META-INF/container.xml", container)
        book.writestr("OEBPS/book.opf", opf)
        book.writestr("OEBPS/nav.xhtml", nav)
        for index, name in enumerate(("Ein stiller Morgen", "Eine neue Nachricht"), 1):
            book.writestr(f"OEBPS/part{index}.xhtml", f'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>{name}</title></head><body><h1>{name}</h1><p>Ein Text für den EPUB-Reader.</p></body></html>')
    return output.getvalue()


class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        command.upgrade(AlembicConfig(str(Path(__file__).resolve().parents[1] / "alembic.ini")), "head")
        cls.hash = auth.PASSWORDS.hash(PASSWORD)

    def setUp(self):
        auth.attempts.by_client.clear()
        with SessionLocal.begin() as db:
            for table in reversed(Base.metadata.sorted_tables):
                if table.name != "settings":
                    db.execute(delete(table))
            prefs = db.get(Settings, 1)
            prefs.youtube_enabled = True
            prefs.links_enabled = True
            prefs.streams_enabled = True
            prefs.mangadex_enabled = True
            prefs.doodstream_enabled = True
            prefs.tvmaze_enabled = True
            prefs.last_refresh = None
            prefs.refresh_requested_at = None
            admin = User(username="admin", name="Admin", password_hash=self.hash, role="admin", status="active")
            db.add(admin)
            db.flush()
            self.admin_id = admin.id
        self.client = TestClient(app, headers=HEADER, base_url="http://testserver")
        self.addCleanup(self.client.close)
        self.login(self.client, "admin")

    def login(self, client, username):
        answer = client.post(BASE_URL + "/auth/login", json={"username": username, "password": PASSWORD})
        self.assertEqual(answer.status_code, 200, answer.text)

    def member_client(self):
        with SessionLocal.begin() as db:
            db.add(User(username="member", name="Member", password_hash=self.hash, role="member", status="active"))
        client = TestClient(app, headers=HEADER, base_url="http://testserver")
        self.addCleanup(client.close)
        self.login(client, "member")
        return client

    def media(self, kind="series", **fields):
        response = self.client.post(BASE_URL + "/media", json={"kind": kind, "title": "Ein neuer Titel", **fields})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]

    def release(self, media, number="1", **fields):
        response = self.client.post(BASE_URL + "/media/" + media + "/releases", json={"number": number, **fields})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]

    def link(self, release, url, kind="link", **fields):
        answer = self.client.post(BASE_URL + "/releases/" + release + "/sources", json={"kind": kind, "url": url, **fields})
        self.assertEqual(answer.status_code, 201, answer.text)
        return answer.json()

    def test_google_pending_approval_promotion_and_revocation(self):
        guest = TestClient(app, headers=HEADER, base_url="http://testserver", follow_redirects=False)
        self.addCleanup(guest.close)
        identity = {"sub": "verified-one", "email": "member@example.org", "name": "Gast"}
        with patch.object(auth, "config", replace(auth.config, google_client_id="test", google_client_secret="test")), \
                patch.object(auth, "google_identity", return_value=identity):
            start = guest.get(BASE_URL + "/auth/google/start")
            self.assertEqual(start.status_code, 303)
            parameters = parse_qs(urlsplit(start.headers["location"]).query)
            self.assertEqual(parameters["code_challenge_method"], ["S256"])
            self.assertEqual(parameters["redirect_uri"], ["http://testserver/api/v1/auth/google/callback"])
            self.assertEqual(self.client.get(BASE_URL + "/admin/settings").json()["google_redirect_uri"],
                             parameters["redirect_uri"][0])
            finish = guest.get(BASE_URL + "/auth/google/callback", params={"state": parameters["state"][0], "code": "test-code"})
            self.assertEqual(finish.headers["location"], "/")
        self.assertEqual(guest.get(BASE_URL + "/home").status_code, 403)
        self.assertEqual(guest.get(BASE_URL + "/admin/users").status_code, 403)
        pending = guest.get(BASE_URL + "/session").json()["user"]
        self.assertEqual(pending["status"], "pending")
        endpoint = BASE_URL + "/admin/users/" + pending["id"]
        self.assertEqual(self.client.patch(endpoint, json={"status": "active", "role": "member"}).status_code, 200)
        self.assertEqual(guest.get(BASE_URL + "/home").status_code, 200)
        self.assertEqual(guest.get(BASE_URL + "/admin/users").status_code, 403)
        self.assertEqual(self.client.patch(endpoint, json={"status": "active", "role": "admin"}).status_code, 200)
        self.assertEqual(guest.get(BASE_URL + "/admin/settings").status_code, 200)
        self.assertEqual(self.client.patch(endpoint, json={"status": "blocked", "role": "member"}).status_code, 200)
        self.assertEqual(guest.get(BASE_URL + "/home").status_code, 401)

    def test_admin_guard_and_preferences(self):
        path = BASE_URL + "/admin/users/" + self.admin_id
        blocked = self.client.patch(path, json={"status": "blocked", "role": "member"})
        self.assertEqual(blocked.status_code, 409)
        data = self.client.get(BASE_URL + "/admin/settings").json()
        data["app_name"] = "Bibliothek"
        data["youtube_enabled"] = False
        denied = self.client.put(BASE_URL + "/admin/settings", headers={"Origin": "https://another.example.com"}, json=data)
        self.assertEqual(denied.status_code, 403)
        success = self.client.put(BASE_URL + "/admin/settings", json=data)
        self.assertEqual(success.status_code, 200, success.text)
        self.assertEqual(self.client.get(BASE_URL + "/session").json()["app_name"], "Bibliothek")
        self.assertFalse(success.json()["youtube_enabled"])

    def test_admin_deletes_a_managed_title_and_its_local_files(self):
        titles = BASE_URL + "/admin/media"
        media_id = self.media(shared=True, title="Entfernbare Serie")
        release_id = self.release(media_id)
        member = self.member_client()
        private_id = member.post(BASE_URL + "/media", json={"kind": "series", "title": "Privater Titel"}).json()["id"]
        self.assertEqual([item["id"] for item in self.client.get(titles, params={"q": "serie", "kind": "series"}).json()["items"]],
                         [media_id])
        self.assertEqual([item["id"] for item in self.client.get(titles).json()["items"]], [media_id])
        self.assertEqual(member.get(titles).status_code, 403)
        self.assertEqual(member.delete(f"{titles}/{media_id}").status_code, 403)
        self.assertEqual(self.client.delete(f"{titles}/{private_id}").status_code, 404)

        uploaded = self.client.put(BASE_URL + "/releases/" + release_id + "/file",
                                   params={"filename": "eins.mp4"}, content=b"\x00\x00\x00\x20ftypmp42" + b"\x00" * 36)
        self.assertEqual(uploaded.status_code, 201, uploaded.text)
        source_id = uploaded.json()["id"]
        image = io.BytesIO()
        Image.new("RGB", (40, 60), "#344966").save(image, "PNG")
        self.assertEqual(self.client.put(f"{BASE_URL}/media/{media_id}/cover", content=image.getvalue()).status_code, 201)
        self.assertEqual(self.client.put(f"{BASE_URL}/media/{media_id}/release-template", json={
            "pattern": "https://series.example.com/folge-{folge}", "daily_time": "11:00",
        }).status_code, 200)
        self.assertEqual(member.put(f"{BASE_URL}/releases/{release_id}/progress", json={"revision": 0, "finished": True}).status_code, 200)
        with SessionLocal.begin() as db:
            db.add(DoodStreamBinding(media_id=media_id, folder_id="43", folder_name="Serie", default_season=1))
            files = [admin.config.storage / key for key in (
                db.get(MediaCover, media_id).storage_key, db.get(Source, source_id).storage_key,
            )]
        self.assertTrue(all(path.is_file() for path in files))

        self.assertEqual(self.client.delete(f"{titles}/{media_id}").status_code, 204)
        self.assertFalse(any(path.exists() for path in files))
        self.assertEqual(self.client.delete(f"{titles}/{media_id}").status_code, 404)
        self.assertEqual(member.get(f"{BASE_URL}/media/{private_id}").status_code, 200)
        with SessionLocal() as db:
            for model, key in [(Media, media_id), (MediaCover, media_id), (DoodStreamBinding, media_id),
                               (ReleaseTemplate, media_id), (Release, release_id), (Source, source_id)]:
                self.assertIsNone(db.get(model, key))
            self.assertIsNone(db.scalar(select(Progress).where(Progress.release_id == release_id)))

    def test_announcement_upload_priority_range_and_new_badge(self):
        media = self.media(shared=True)
        release = self.release(media, announced_at=now() + 86400)
        self.assertEqual(self.client.get(BASE_URL + "/home").json()["new"], [])
        self.link(release, "https://www.youtube.com/watch?v=Example0001", "embed")
        self.link(release, "https://video.example.com/video.m3u8", "stream")
        data = b"\x00\x00\x00\x20ftypmp42" + b"\x00" * 36
        uploaded = self.client.put(
            BASE_URL + "/releases/" + release + "/file", params={"filename": "folge.mp4"}, content=data,
        )
        self.assertEqual(uploaded.status_code, 201, uploaded.text)
        url = uploaded.json()["url"]
        sources = self.client.get(BASE_URL + "/media/" + media).json()["releases"][0]["sources"]
        self.assertEqual([source["kind"] for source in sources], ["upload", "stream", "embed"])
        ranged = self.client.get(url, headers={"Range": "bytes=0-11"})
        self.assertEqual(ranged.status_code, 206)
        self.assertEqual(ranged.content, data[:12])
        self.assertEqual(TestClient(app).get(url).status_code, 401)
        self.assertEqual(self.client.get(BASE_URL + "/home").json()["new"][0]["new_count"], 1)
        path = BASE_URL + "/releases/" + release + "/progress"
        changed = self.client.put(path, json={"revision": 0, "source_id": sources[0]["id"], "seconds": 9, "duration": 12, "finished": True})
        self.assertEqual(changed.status_code, 200, changed.text)
        self.assertEqual(self.client.get(BASE_URL + "/home").json()["new"], [])
        stale = self.client.put(path, json={"revision": 0, "seconds": 4})
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(self.member_client().get(path).json()["revision"], 0)

    def test_asura_preference_keeps_same_release_and_progress(self):
        media = self.media(kind="manhwa")
        release = self.release(media, number="6.5")
        manga_k = self.link(release, "https://mangak.io/title/chapter-6-5", language="en")
        self.link(release, "https://asurascans.com/comics/title/chapter-6-5", language="en")
        sources = self.client.get(BASE_URL + "/media/" + media).json()["releases"][0]["sources"]
        self.assertEqual([source["provider"] for source in sources], ["asura", "mangak"])
        response = self.client.put(BASE_URL + "/releases/" + release + "/progress",
                                   json={"revision": 0, "source_id": manga_k["id"], "page": 12})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.client.get(BASE_URL + "/home").json()["resume"][0]["resume"]["progress"]["page"], 12)

    def test_private_book_upload_and_bookmark(self):
        response = self.client.post(BASE_URL + "/uploads/epub", params={"filename": "sample.epub"}, content=epub_bytes())
        self.assertEqual(response.status_code, 201, response.text)
        book = response.json()
        media = self.client.get(BASE_URL + "/media/" + book["id"]).json()
        self.assertEqual(media["title"], "Die Nachricht")
        url = media["releases"][0]["sources"][0]["url"]
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.member_client().get(url).status_code, 404)
        path = BASE_URL + "/releases/" + book["release_id"]
        saved = self.client.put(path + "/progress", json={"revision": 0, "cfi": "epubcfi(/6/2!/4/2/1:0)"})
        self.assertEqual(saved.status_code, 200, saved.text)
        marked = self.client.post(path + "/bookmarks", json={"label": "Anfang", "cfi": saved.json()["cfi"]})
        self.assertEqual(marked.status_code, 201, marked.text)

    def test_mangadex_baseline_and_distinct_new_chapter(self):
        def chapter(number, external):
            return {"id": external, "attributes": {"chapter": number, "readableAt": datetime.fromtimestamp(now() - 3, timezone.utc).isoformat()}}

        media = self.media(kind="manga", provider="mangadex", external_id=MEDIA_ID)
        first = chapter("1", "95137d79-53de-4ddf-80b6-6b1f187a057c")
        second = chapter("2", "f9c2c2d4-0ddc-4c44-82e8-f71544ff1832")
        with SessionLocal() as db, patch.object(providers, "download_feed", return_value=[first]):
            providers.refresh_manga(db, media)
        self.assertEqual(self.client.get(BASE_URL + "/home").json()["new"], [])
        with SessionLocal() as db, patch.object(providers, "download_feed", return_value=[second, first]):
            providers.refresh_manga(db, media)
            providers.refresh_manga(db, media)
        result = self.client.get(BASE_URL + "/home").json()
        self.assertEqual(result["new"][0]["new_count"], 1)
        self.assertEqual(result["new"][0]["release_count"], 2)


    def test_doodstream_folder_bootstrap_and_new_episode_sync(self):
        def video(code, title, folder, public=1):
            return {"file_code": code, "title": title, "fld_id": folder, "canplay": 1, "public": public}

        data = {
            ("10", 1): [video("episode0001", "Beispiel.S01E01.1080p.mp4", "10")],
            ("10", 2): [video("private0001", "Beispiel S01E02.mp4", "10", public=0)],
            ("20", 1): [video("episode0204", "Folge 4.mp4", "20")],
        }

        def answer(route, fld_id, page=1, **_):
            if route == "folder/list":
                tree = {
                    "0": [{"fld_id": "10", "name": "Beispielserie"}],
                    "10": [{"fld_id": "20", "name": "Staffel 2"}],
                }
                return {"folders": tree.get(fld_id, [])}
            return {"total_pages": 2 if fld_id == "10" else 1, "files": data[(fld_id, page)]}

        path = BASE_URL + "/admin/doodstream"
        payload = {"folder_id": "10", "folder_name": "Beispielserie"}
        with patch.object(doodstream, "api_result", side_effect=answer):
            self.assertEqual(self.client.get(path + "/folders").json(), [{"id": "10", "name": "Beispielserie"}])
            imported = self.client.post(path + "/import", json=payload)
            self.assertEqual(imported.status_code, 202, imported.text)
            media_id = imported.json()["id"]
            self.assertEqual(self.client.post(path + "/import", json=payload).json()["id"], media_id)

            worker.refresh_if_due()
            details_path = BASE_URL + "/media/" + media_id
            first = self.client.get(details_path).json()
            self.assertEqual(first["title"], "Beispielserie")
            self.assertEqual([(r["season"], r["number"]) for r in first["releases"]], [(1, "01"), (2, "4")])
            self.assertEqual(first["new_count"], 0)
            release = first["releases"][0]
            embeds = release["sources"]
            self.assertEqual(embeds[0]["url"], "https://player.example.com/e/episode0001")
            self.assertEqual(embeds[0]["kind"], "embed")

            release_path = BASE_URL + "/releases/" + release["id"]
            video_bytes = b"\x00\x00\x00\x20ftypmp42" + b"\x00" * 36
            upload = self.client.put(release_path + "/file?filename=folge.mp4", content=video_bytes)
            self.assertEqual(upload.status_code, 201, upload.text)
            watched = self.client.put(release_path + "/progress", json={"revision": 0, "finished": True})
            self.assertEqual(watched.status_code, 200, watched.text)

            data[("10", 2)].append(video("episode0103", "Beispiel S01E03.mp4", "10"))
            for _ in range(2):
                self.client.post(BASE_URL + "/admin/refresh")
                worker.refresh_if_due()
            latest = self.client.get(details_path).json()
            self.assertEqual(latest["new_count"], 1)
            self.assertEqual(latest["release_count"], 3)
            self.assertEqual(latest["releases"][0]["id"], release["id"])
            self.assertTrue(latest["releases"][0]["progress"]["finished"])
            self.assertEqual([source["kind"] for source in latest["releases"][0]["sources"]], ["upload", "embed"])
            self.assertEqual(latest["releases"][0]["sources"][1]["id"], embeds[0]["id"])

        with patch.object(doodstream, "api_result", side_effect=doodstream.DoodStreamError("Testweise nicht erreichbar.")):
            self.client.post(BASE_URL + "/admin/refresh")
            worker.refresh_if_due()
        self.assertEqual(self.client.get(details_path).json()["release_count"], 3)
        binding = self.client.get(path + "/bindings/" + media_id).json()
        self.assertEqual(binding["sync_error"], "Testweise nicht erreichbar.")
        self.assertNotIn("api_key", binding)
        member = self.member_client()
        self.assertEqual(member.get(path + "/folders").status_code, 403)
        self.assertEqual(member.post(path + "/import", json=payload).status_code, 403)

    def test_doodstream_can_bind_an_existing_title_and_merge_episode_numbers(self):
        media_id = self.media()
        release_id = self.release(media_id, number="4", season=3)
        response = self.client.post(BASE_URL + "/admin/doodstream/import", json={
            "media_id": media_id, "folder_id": "56", "folder_name": "Ordner für Staffel 3", "default_season": 3,
        })
        self.assertEqual(response.status_code, 202, response.text)
        video = doodstream.Video("existingatt4", "Episode 04", 3, "04")
        with SessionLocal() as db, patch.object(doodstream, "folder_videos", return_value=[video]):
            doodstream.refresh(db, media_id)
        releases = self.client.get(BASE_URL + "/media/" + media_id).json()["releases"]
        self.assertEqual(len(releases), 1)
        self.assertEqual(releases[0]["id"], release_id)
        self.assertEqual(releases[0]["sources"][0]["url"], "https://player.example.com/e/existingatt4")


    def test_title_link_imports_mangadex_once_and_tracks_the_chapters(self):
        manga = {
            "id": MEDIA_ID,
            "attributes": {"title": {"en": "Testmanga"}, "originalLanguage": "ja", "contentRating": "safe"},
        }
        chapter_id = "95137d79-53de-4ddf-80b6-6b1f187a057c"
        chapter = {
            "id": chapter_id,
            "attributes": {"chapter": "2", "readableAt": datetime.fromtimestamp(now() - 1, timezone.utc).isoformat()},
        }

        def answer(url, params):
            if url == f"https://api.mangadex.org/manga/{MEDIA_ID}":
                return {"data": manga}
            self.assertEqual(url, f"https://api.mangadex.org/manga/{MEDIA_ID}/feed")
            self.assertEqual(params["translatedLanguage[]"], "de")
            return {"data": [chapter], "total": 1}

        path = BASE_URL + "/title-links"
        request = {"url": f"https://mangadex.org/title/{MEDIA_ID}/testmanga", "language": "de"}
        with patch.object(providers, "json_get", side_effect=answer):
            created = self.client.post(path, json=request)
            self.assertEqual(created.status_code, 202, created.text)
            media_id = created.json()["id"]
            self.assertEqual(self.client.post(path, json=request).json()["id"], media_id)
            worker.refresh_if_due()
        media = self.client.get(BASE_URL + "/media/" + media_id).json()
        self.assertEqual(media["title_feeds"][0]["name"], "MangaDex")
        self.assertEqual(media["releases"][0]["sources"][0]["url"], f"https://mangadex.org/chapter/{chapter_id}")
        self.assertEqual(media["new_count"], 0)

    def test_mangadex_fetches_beyond_first_five_feed_pages(self):
        def answer(_, params):
            offset = params["offset"]
            return {"data": [offset] * min(100, 502 - offset), "total": 502}

        with patch.object(providers, "json_get", side_effect=answer), patch.object(providers.time, "sleep"):
            self.assertEqual(len(providers.download_feed(MEDIA_ID, "en", None)), 502)

    def test_tvmaze_adds_episode_dates_to_existing_title(self):
        media_id = self.media(provider="tmdb", external_id="tv:501")
        release_id = self.release(media_id)
        episodes = [
            {"id": 124, "season": 1, "number": 1, "name": "Erste Folge", "airdate": "2026-12-01"},
            {"id": 125, "season": 1, "number": 2, "name": "Zweite Folge", "airdate": "2027-01-05"},
        ]

        def answer(url, *args):
            if url == "https://api.tvmaze.com/shows/123":
                return {"id": 123, "name": "Serie", "summary": "<p>Ein Test</p>"}
            self.assertEqual(url, "https://api.tvmaze.com/shows/123/episodes")
            return episodes

        path = BASE_URL + "/title-links"
        payload = {"url": "https://www.tvmaze.com/shows/123/serie", "media_id": media_id}
        with patch.object(providers, "json_get", side_effect=answer):
            linked = self.client.post(path, json=payload)
            self.assertEqual(linked.status_code, 202, linked.text)
            worker.refresh_if_due()
            worker.refresh_if_due()
        media = self.client.get(BASE_URL + "/media/" + media_id).json()
        self.assertEqual(media["provider"], "tmdb")
        self.assertEqual(media["title_feeds"][0]["name"], "TVmaze")
        self.assertEqual(media["release_count"], 2)
        self.assertEqual(media["releases"][0]["id"], release_id)
        self.assertIsNotNone(media["releases"][1]["announced_at"])
        self.assertEqual(media["releases"][1]["sources"], [])
        self.assertEqual(media["new_count"], 0)
        self.assertEqual(self.client.post(path, json={"url": "https://example.com/series/123"}).status_code, 422)

    def test_daily_template_import_resumes_after_missing_and_switches_seasons(self):
        media_id = self.media()
        path = BASE_URL + "/media/" + media_id + "/release-template"
        form = {
            "pattern": "https://series.example.com/title/staffel-{season}/folge-{folge:02d}",
            "daily_time": "18:30",
        }
        stamp = now()
        with patch.object(release_templates, "now", return_value=stamp):
            configured = self.client.put(path, json=form)
            self.assertEqual(configured.status_code, 200, configured.text)
        existing = {"/title/staffel-1/folge-01", "/title/staffel-1/folge-02", "/title/staffel-2/folge-01"}
        with patch.object(release_templates, "public_address", return_value="1.1.1.1"), \
                patch.object(release_templates, "page_exists", side_effect=lambda host, address, path: path in existing) as probes, \
                patch.object(release_templates.time, "sleep"):
            with SessionLocal() as db, patch.object(release_templates, "now", return_value=stamp):
                release_templates.check_due(db)
            setup = self.client.get(path).json()
            self.assertTrue(setup["initial_complete"])
            scheduled = setup["next_check_at"]
            local = datetime.fromtimestamp(scheduled, ZoneInfo("Europe/Luxembourg"))
            self.assertEqual(local.strftime("%H:%M"), "18:30")
            found = self.client.get(BASE_URL + "/media/" + media_id).json()
            self.assertEqual(found["new_count"], 0)
            self.assertEqual([(r["season"], r["number"]) for r in found["releases"]], [(1, "1"), (1, "2"), (2, "1")])
            self.assertTrue(found["releases"][0]["sources"][0]["url"].endswith("folge-01"))
            existing.add("/title/staffel-2/folge-02")
            probes.reset_mock()
            with SessionLocal() as db, patch.object(release_templates, "now", return_value=scheduled - 1):
                release_templates.check_due(db)
            probes.assert_not_called()
            with SessionLocal() as db, patch.object(release_templates, "now", return_value=scheduled):
                release_templates.check_due(db)
        latest = self.client.get(BASE_URL + "/media/" + media_id).json()
        self.assertEqual(latest["release_count"], 4)
        self.assertEqual(latest["new_count"], 1)
        self.assertEqual(self.member_client().put(path, json=form).status_code, 403)

    def test_template_requires_configured_origin_and_pauses_on_http_errors(self):
        media_id = self.media(kind="manga")
        path = BASE_URL + "/media/" + media_id + "/release-template"
        form = {"pattern": "https://series.example.com/manga/chapter-{chapter}", "daily_time": "11:00"}
        forbidden = self.client.put(path, json=form | {"pattern": "https://other.example.com/chapter-{chapter}"})
        self.assertEqual(forbidden.status_code, 422)
        self.assertEqual(self.client.put(path, json=form).status_code, 200)
        with patch.object(release_templates, "public_address", return_value="1.1.1.1"), \
                patch.object(release_templates, "page_exists", side_effect=[True, release_templates.ProbeError("HTTP 429")]), \
                patch.object(release_templates.time, "sleep"), SessionLocal() as db:
            release_templates.check_due(db)
        current = self.client.get(path).json()
        self.assertFalse(current["initial_complete"])
        self.assertEqual(current["error"], "HTTP 429")
        media = self.client.get(BASE_URL + "/media/" + media_id).json()
        self.assertEqual([r["number"] for r in media["releases"]], ["1"])
        with SessionLocal() as db:
            row = db.get(ReleaseTemplate, media_id)
            self.assertEqual(row.next_number, 2)

    def test_template_preview_query_parameters_inline_links_and_manual_check(self):
        media_id = self.media()
        path = f"{BASE_URL}/media/{media_id}/release-template"
        form = {
            "pattern": "https://series.example.com/watch?season={staffel}&episode={episode:02d}",
            "daily_time": "19:33", "start_season": 2, "start_number": 4,
        }
        self.assertEqual(self.client.post(path + "/preview", json=form | {
            "pattern": "https://series.example.com/watch?{folge}=4",
        }).status_code, 422)
        self.assertEqual(self.member_client().post(path + "/preview", json=form).status_code, 403)
        with patch.object(release_templates, "public_address", return_value="93.184.216.34"), \
                patch.object(release_templates, "request_status", side_effect=[
                    (308, "/watch/?season=2&episode=04"), (200, None),
                ]) as requests, patch.object(release_templates.time, "sleep"):
            preview = self.client.post(path + "/preview", json=form).json()
            self.assertEqual(preview, {
                "status": "found", "url": "https://series.example.com/watch?season=2&episode=04", "error": None,
            })
            self.assertEqual(requests.call_args.args[2], "/watch/?season=2&episode=04")

        with patch.object(release_templates, "public_address", return_value="93.184.216.34"), \
                patch.object(release_templates, "request_status", return_value=(302, "https://other.example.com/watch")) as requests:
            rejected = self.client.post(path + "/preview", json=form).json()
            self.assertEqual(rejected["status"], "error")
            self.assertEqual(requests.call_count, 1)

        self.assertEqual(self.client.put(path, json=form).status_code, 200)
        with patch.object(release_templates, "public_address", return_value="93.184.216.34"), \
                patch.object(release_templates, "page_exists", side_effect=[True, False, False]), \
                patch.object(release_templates.time, "sleep"), SessionLocal() as db:
            release_templates.check_due(db)
        first = self.client.get(f"{BASE_URL}/media/{media_id}").json()["releases"][0]
        self.assertTrue(first["sources"][0]["inline_page"])
        self.assertFalse(self.link(first["id"], "https://other.example.com/watch")["inline_page"])
        self.assertFalse(self.link(first["id"], "https://video.example.com/video.m3u8", "stream")["inline_page"])
        self.assertGreater(self.client.get(path).json()["next_check_at"], now())
        checked = self.client.post(path + "/check")
        self.assertEqual(checked.status_code, 202, checked.text)
        self.assertLessEqual(checked.json()["next_check_at"], now())
        self.assertEqual(checked.json()["next_number"], 5)

    def test_custom_cover_is_converted_and_visible_only_to_allowed_accounts(self):
        media_id = self.media()
        path = BASE_URL + "/media/" + media_id + "/cover"
        buffer = io.BytesIO()
        Image.new("RGB", (240, 320), "#344966").save(buffer, "PNG")
        uploaded = self.client.put(path, content=buffer.getvalue())
        self.assertEqual(uploaded.status_code, 201, uploaded.text)
        cover = uploaded.json()["cover"]
        self.assertEqual(self.client.get(BASE_URL + "/media/" + media_id).json()["cover"], cover)
        response = self.client.get(cover)
        self.assertEqual(response.headers["content-type"], "image/jpeg")
        self.assertTrue(response.content.startswith(b"\xff\xd8"))
        self.assertEqual(self.member_client().get(cover).status_code, 404)
        self.assertEqual(self.client.put(path, content=b"kein Bild").status_code, 422)
        self.assertEqual(self.client.get(path).status_code, 200)

    def test_in_app_mangadex_pages_use_the_public_api_and_title_permissions(self):
        chapter_id = "9f42420b-e7df-4d19-8f91-24ea13525d20"
        group_id = "2bc19c20-3771-433d-b68b-5db7803e6964"
        release = self.release(self.media("manga"))
        source = self.link(release, f"https://mangadex.org/chapter/{chapter_id}/1")
        self.assertTrue(source["chapter_reader"])
        manifest_path = f"{BASE_URL}/sources/{source['id']}/manga/pages"
        image_path = manifest_path + "/1"
        metadata = {"data": {
            "id": chapter_id, "attributes": {"pages": 2},
            "relationships": [{"type": "scanlation_group", "id": group_id, "attributes": {"name": "Testgruppe"}}],
        }}
        images = {"baseUrl": "https://test-node.mangadex.network/signed-token", "chapter": {
            "hash": "d" * 32, "data": ["1-test.png", "2-test.png"],
        }}
        self.addCleanup(manga_reader.load_chapter.cache_clear)
        with patch.object(providers, "json_get", side_effect=[metadata, images]) as upstream, \
                patch.object(manga_reader, "fetch_image", return_value=(b"fixture image", "image/png", True)) as fetch, \
                patch.object(manga_reader, "report_image") as report:
            other = self.member_client()
            self.assertEqual(other.get(manifest_path).status_code, 404)
            self.assertEqual(other.get(image_path).status_code, 404)
            upstream.assert_not_called()
            listing = self.client.get(manifest_path)
            self.assertEqual(listing.status_code, 200, listing.text)
            self.assertEqual(listing.json(), {
                "pages": [image_path, manifest_path + "/2"],
                "groups": [{"name": "Testgruppe", "url": f"https://mangadex.org/group/{group_id}"}],
            })
            page = self.client.get(image_path)
            self.assertEqual(page.headers["content-type"], "image/png")
            self.assertEqual(page.content, b"fixture image")
            self.assertEqual(self.client.get(manifest_path + "/3").status_code, 404)
            upstream.assert_called_with(f"{providers.MANGADEX}/at-home/server/{chapter_id}", {"forcePort443": "true"})
            fetch.assert_called_once_with(f"{images['baseUrl']}/data/{'d' * 32}/1-test.png")
            self.assertTrue(report.call_args.args[1])

        manga_reader.load_chapter.cache_clear()
        with patch.object(providers, "config", replace(providers.config, mangadex_blocked_groups=frozenset({group_id}))), \
                patch.object(providers, "json_get", return_value=metadata) as upstream:
            self.assertEqual(self.client.get(manifest_path).status_code, 404)
            self.assertEqual(upstream.call_count, 1)

        with patch.object(providers, "json_get", side_effect=[metadata, images | {"baseUrl": "https://other.example.com"}]), \
                patch.object(manga_reader, "fetch_image") as fetch:
            self.assertEqual(self.client.get(image_path).status_code, 502)
            fetch.assert_not_called()

    def test_video_links_from_approved_hosts_can_use_the_native_player(self):
        release = self.release(self.media("film"))
        self.assertTrue(self.link(release, "https://video.example.com/my-film.mp4")["native_stream"])
        self.assertFalse(self.link(release, "https://other.example.com/my-film.mp4")["native_stream"])


if __name__ == "__main__":
    unittest.main()
