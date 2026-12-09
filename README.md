# BastiMedia

Private Medienbibliothek für eigene Video-Uploads, EPUBs und externe Quellen. BastiMedia merkt sich Folgen, Kapitel und Lesepositionen pro Account und zeigt verfügbare neue Inhalte auf dem Dashboard.

Die [Projektbeschreibung](./Projekt_beschreibung.md) beschreibt das langfristige Ziel. Der [Umsetzungsplan](./Umsetzungsplan.md) enthält Quellenrecherche und geplante Erweiterungen.

## Mit Docker starten

Voraussetzung ist Docker mit Compose. Lege eine lokale `.env` an und trage in `POSTGRES_PASSWORD` ein zufällig erzeugtes Passwort ein.

```bash
cp .env.example .env
docker compose up --build -d
docker compose exec api python -m app.bootstrap --username admin
```

Der letzte Befehl fragt das Admin-Passwort verdeckt ab. Lokal erreichst du das Dashboard unter `http://localhost:8787`. Melde dich mit diesem Account an und öffne **Admin → Accounts** oder **Admin → Einstellungen**.

Die Migration läuft vor API und Worker. Um den Status zu prüfen, verwende `docker compose ps` oder `docker compose logs api worker`. Mit `docker compose down` stoppst du die Anwendung. PostgreSQL und Uploads liegen in Docker-Volumes.

## Accounts und Google-Anmeldung

1. Erstelle in Google Cloud eine OAuth-Client-ID vom Typ **Webanwendung**. Setze für `ms.bastiwood.com` **Autorisierte JavaScript-Quellen** auf `https://ms.bastiwood.com` und **Autorisierte Weiterleitungs-URIs** auf `https://ms.bastiwood.com/api/v1/auth/google/callback`. Google verlangt die genaue Weiterleitungs-URI einschließlich `/api/v1`.
2. Setze `APP_ORIGIN=https://ms.bastiwood.com` sowie `GOOGLE_CLIENT_ID` und `GOOGLE_CLIENT_SECRET` in der Serverkonfiguration. Starte die Compose-Dienste mit `docker compose up -d` neu, wenn du die `.env` angepasst hast. BastiMedia zeigt die erwartete Weiterleitungs-URI unter **Admin → Einstellungen → Serverstatus** an.
3. Neue Google-Accounts erhalten den Status **Wartet auf Freigabe**. Ein Admin kann sie als Mitglied oder als Admin freigeben. Aktiven Mitgliedern kann er später Adminrechte geben. Sperren beendet ihre Sitzungen. Mindestens ein aktiver Admin muss bestehen bleiben.

Die Anmeldung bindet den Google-Account an seinen stabilen OpenID-Connect-Identifier. Bibliothek, Fortschritt, Notizen und Lesezeichen gehören jeweils dem freigegebenen Account. Eigene Titel sind privat. Admins können ausgewählte Titel für alle freigegebenen Accounts sichtbar machen.

Bei einer Google-OAuth-App im Testmodus füge die vorgesehenen Accounts als Testnutzer in der Google-Konsole hinzu. Die Freigabe im Dashboard verwaltet zusätzlich den Zugang zu BastiMedia. [Google OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect)

## Titel löschen

Unter **Admin → Titel** findest du deine eigenen und die freigegebenen Titel. Wähle **Titel löschen** und bestätige den gewünschten Titel. BastiMedia entfernt die Folgen, hochgeladenen Dateien, Cover, Fortschritte und automatischen Zuordnungen dieses Titels aus der Mediathek.

## Quellen und Dateien

- **Eigener Upload.** Erstelle einen Titel und eine Folge, und lade dafür eine MP4-Datei hoch. H.264 mit AAC ist der empfohlene Einstieg für browserübergreifende Wiedergabe. Eigene Uploads stehen pro Folge vor externen Quellen.
- **EPUB.** Die Aktion „EPUB hochladen“ übernimmt Titel, Autor und Cover aus der Datei. Der Reader scrollt durchgehend über Kapitelgrenzen hinweg. Oben siehst du die aktuelle Seite und die Seitenzahl. Trage eine Zahl ein und drücke Enter oder **Springen**. Die App nummeriert feste Lesepositionen im EPUB, damit Seitensprünge auch mit einer anderen Schriftgröße funktionieren. Die genaue Position, Inhaltsverzeichnis, Schriftgrößen, Lesethemen und Lesezeichen stehen im Reader zur Verfügung.
- **Offizieller Player.** Füge bei einer Folge einen freigegebenen YouTube- oder Vimeo-Link als Player hinzu. Der Videohoster entscheidet über die Wiedergabe auf deiner Domain. [YouTube-Player](https://developers.google.com/youtube/player_parameters) · [Vimeo-Einbettung](https://help.vimeo.com/hc/en-us/articles/35536537460241-About-embedding-videos)
- **Autorisierter Stream.** `VIDEO_ORIGINS` akzeptiert kommagetrennte HTTPS-Ursprünge deiner freigegebenen Videohosts. Danach kann ein direkter MP4- oder HLS-Link von diesen Hosts als Quelle gespeichert werden. Für HLS müssen Manifest, Segmente und eventuelle Schlüssel im Browser erreichbar sein. Bei browserseitigem HLS mit hls.js muss der Host CORS für deine App erlauben.
- **Externer Link.** Speichere eine Folgen- oder Kapiteladresse. Links und offizielle Player unterstützen die manuelle Fortschrittsverwaltung. Sobald ein Asura-Kapitellink in der bevorzugten Sprache vorhanden ist, wird er gegenüber den anderen externen Comicquellen bevorzugt. MangaK.io steht am Ende der Quellenreihenfolge.
- **Metadaten und Kapitel.** `TMDB_READ_TOKEN` aktiviert die Titel- und Coversuche für Filme, Serien und Anime. MangaDex-Titel können ausgewählt und zum Kapitelabgleich verfolgt werden. Der Worker prüft die Kapitel regelmäßig. Im Admin-Dashboard lassen sich Quellen aktivieren und ein Abgleich anstoßen. Setze beim Anlegen eines Titels die gewünschte Kapitelsprache.
- **Neue Inhalte.** Ein fertiger Upload, ein neuer Folgenlink oder ein bestätigtes Kapitel kann den NEU-Badge auslösen. Bereits vorhandene Kapitel bilden beim ersten MangaDex-Abgleich den Ausgangsbestand. Ein angekündigtes Release wird verfügbar, sobald eine Quelle dafür hinterlegt ist. Gelesene oder gesehene Releases fallen aus dem Zähler.

Serien, Anime und Filme öffnen eigene Uploads, freigegebene Player und direkte MP4- oder HLS-Links von `VIDEO_ORIGINS` in der Wiedergabeansicht. Das gilt auch für nummerierte Videolinks aus URL-Vorlagen. Einbettbare Folgen-, Film- oder Kapitelseiten benötigen ihren HTTPS-Ursprung in `RELEASE_URL_ORIGINS`. Ist für ein Release eine Wiedergabe in BastiMedia möglich, öffnet die App standardmäßig eine passende Quelle.

**MangaDex-Kapitel** öffnen ihre Bilder als durchgehenden Lesestreifen mit Seitensprung und gespeichertem Fortschritt. Der Reader verwendet MangaDex@Home und zeigt die beteiligten Scanlation-Gruppen an. Für externe Kapitel kannst du eine vom Anbieter zur Einbettung freigegebene Seite als Quelle hinterlegen. Über `MANGADEX_BLOCKED_GROUPS` kannst du kommagetrennte MangaDex-Gruppen-IDs vom Abgleich und Bildreader ausschließen. [MangaDex API und Nutzungsbedingungen](https://gitlab.com/mangadex-pub/mangadex-api-docs)

### Einen Titel per Link verfolgen

Öffne **Per Titellink hinzufügen** und füge eine MangaDex-Titelseite oder eine TVmaze-Serienseite mit Titel-ID ein. Für einen vorhandenen Titel gibt es im Titeldetail **Titelseite verbinden**. MangaDex ergänzt die Leselinks zu Kapiteln in der ausgewählten Sprache. TVmaze ergänzt die Folgenliste und ihre Sendetermine. Eine Folge wird als verfügbar angezeigt, sobald eine Wiedergabequelle dafür vorliegt. [MangaDex API](https://gitlab.com/mangadex-pub/mangadex-api-docs) · [TVmaze API](https://www.tvmaze.com/api)

### Folgen oder Kapitel mit einer URL-Vorlage finden

Trage die HTTPS-Ursprünge deiner freigegebenen Quellen für nummerierte Folgen oder Kapitel in `RELEASE_URL_ORIGINS` ein. Die folgenden Adressen sind Beispiele. Danach aktualisierst du die Dienste mit `docker compose up --build -d`.

```env
RELEASE_URL_ORIGINS=https://video.example.com,https://comics.example.com
```

Wähle im Titel als Admin **URL-Vorlage** und setze die erste Nummer und die tägliche Uhrzeit in `Europe/Luxembourg`. **Erste URL prüfen** zeigt dir vor dem Speichern die erzeugte Adresse und ob die erste Seite erreichbar ist. Platzhalter funktionieren im Pfad und in Werten von URL-Parametern.

```text
https://video.example.com/serie/staffel-{season}/folge-{folge}
https://video.example.com/serie?staffel={season}&episode={folge}
https://comics.example.com/titel/chapter-{chapter}
```

Für führende Nullen kannst du zum Beispiel `{folge:02d}` für `01` verwenden. Der erste Lauf übernimmt vorhandene Links. Die nächsten Läufe setzen beim ersten fehlenden Eintrag an. Bei einer Vorlage mit Staffel prüft der Worker auch Folge 1 der nächsten Staffel. Neue gefundene Folgen und Kapitel erhalten **NEU**. Große Bestände werden abschnittsweise verarbeitet. Nummernlücken markieren das Ende der aktuellen Reihe. **Jetzt prüfen** stößt einen Abgleich vor dem nächsten geplanten Lauf an.

Der Abgleich ist für freigegebene Quellen vorgesehen, die fehlende Seiten mit HTTP 404 oder 410 melden. Webseiten, die bei fehlenden Seiten immer HTTP 200 zurückgeben, brauchen einen Anbieteradapter. Die Prüfung speichert gefundene Links beim Titel und folgt einer Weiterleitung, die nur den abschließenden Schrägstrich ergänzt oder entfernt. Bei anderen Weiterleitungen, Fehlern oder Zugriffslimits setzt der Worker am gleichen Eintrag fort.

Folgen- und Kapitelseiten auf den eingetragenen Ursprüngen öffnen sich in der Wiedergabeansicht. Die Quelle muss das Einbetten auf deiner BastiMedia-Domain erlauben. Die Wiedergabeansicht bietet auch einen Link zur Originalseite. [Einbettung im Browser](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors)

### Eigenes Cover

Im Titeldetail öffnest du **Eigenes Cover** und lädst JPG, PNG oder WebP bis 10 MB hoch. BastiMedia bereitet das Bild als Cover auf und zeigt es in deiner Bibliothek an.

### Serien aus DoodStream importieren

Der Import verwendet die Ordner und abspielbaren, freigegebenen Dateien des verbundenen DoodStream-Accounts. Nutze dafür Inhalte, die du einbetten darfst. Ein Administrator wählt einmal einen Ordner. BastiMedia legt daraus einen Titel an oder verbindet den Ordner mit einem vorhandenen Titel. [DoodStream-API](https://doodstream.com/api-docs)

1. Trage in der `.env` auf dem Server den API-Key deines DoodStream-Accounts als `DOODSTREAM_API_KEY` ein. Kopiere aus dem offiziellen Embed-Link eines eigenen Videos den HTTPS-Ursprung als `DOODSTREAM_EMBED_ORIGIN`. Für `https://player.example.com/e/dateicode` lautet der Ursprung `https://player.example.com`. [DoodStream Embed-Hilfe](https://help.doodstream.com/en/article/how-to-get-embed-code-altpnu/)
2. Starte die aktualisierten Dienste mit `docker compose up --build -d`. In BastiMedia findest du **DoodStream importieren** auf der Startseite. Für einen vorhandenen Titel nutze **DoodStream-Ordner verbinden** im Titel.
3. Wähle den Serienordner in deinem Account. Dateinamen wie `S02E03`, `2x03` oder `Folge 3` ordnen Videos Folgen zu. Unterordner wie `Staffel 2` setzen die Staffel für Dateien mit einer bloßen Folgennummer. Im Titeldetail siehst du den Stand des Abgleichs.

Der Worker übernimmt die vorhandenen Folgen als Ausgangsbestand. Später eingetroffene Folgen erhalten einen **NEU**-Badge. Eine eigene MP4-Datei hat weiterhin Vorrang für dieselbe Folge. DoodStream-Videos öffnen den offiziellen eingebetteten Player. Für dessen Fortschritt stehen die manuellen Aktionen in BastiMedia zur Verfügung. Unter **Admin → Einstellungen** kannst du den Abgleich anstoßen und das Intervall ändern.

## Serveradresse, iPhone und Backups

Setze `APP_ORIGIN=https://ms.bastiwood.com`, wenn diese Subdomain für BastiMedia eingerichtet ist. Der Caddy-Dienst ist standardmäßig unter `127.0.0.1:8787` erreichbar. Richte deinen HTTPS-Reverse-Proxy beziehungsweise den am Host laufenden Tunnel auf diesen Port. Wird der Tunnel selbst als Container betrieben, verbinde ihn mit dem Compose-Netzwerk und verwende `http://gateway:8080` als internen Ursprung. Die Anwendung erwartet genau einen öffentlichen Ursprung. Der Gateway leitet API und Videodateien direkt an FastAPI weiter.

Die Upload-Grenzen des Proxys gelten zusätzlich zur App-Konfiguration. Plane große Videodateien und privaten Videozugriff über einen dafür geeigneten LAN- oder VPN-Zugang, abhängig vom genutzten Proxy und seinen Bedingungen. Auf dem iPhone öffnest du die HTTPS-Adresse in Safari und wählst **Zum Home-Bildschirm → Als Web-App öffnen**. [Cloudflare Upload-Grenzen](https://developers.cloudflare.com/support/troubleshooting/http-status-codes/4xx-client-error/error-413/) · [Apple-Anleitung](https://support.apple.com/en-ie/guide/iphone/iphea86e5236/27/ios/27)

Sichere die PostgreSQL-Daten und das Medien-Volume gemeinsam. Lege bei größeren Änderungen ein Backup an und bewahre die OAuth-Konfiguration getrennt davon auf. Für ein konsistentes Backup pausierst du Uploads und Worker während der Sicherung. Folgende Befehle schreiben ein Datenbank-Dump und ein Archiv des Medien-Volumes in das aktuelle Verzeichnis.

```bash
docker compose stop gateway worker
docker compose exec -T db pg_dump -U bastimedia -Fc bastimedia > bastimedia-db.dump
docker compose exec -T api tar -C /var/lib/bastimedia -czf - . > bastimedia-medien.tar.gz
docker compose start worker gateway
```

Stelle beide Archive auf einer frischen, getrennten Compose-Installation wieder her und prüfe Login, Buchposition und Wiedergabe. Nutze für das Dump `pg_restore` mit der Ziel-Datenbank und für die Uploads `tar -xzf` im Medien-Volume. Schütze die Archive wie die laufende Mediathek.

## Entwicklung

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head
.venv/bin/python -m app.bootstrap
.venv/bin/uvicorn app.main:app --no-access-log
```

In einem zweiten Terminal im Repository:

```bash
cd frontend
npm ci
npm run dev
```

Der lokale Web-Ursprung ist `http://localhost:3000`. Ohne Datenbankkonfiguration nutzt das Backend eine temporär geeignete SQLite-Datei für die Entwicklung. Der Compose-Betrieb nutzt PostgreSQL. Starte lokal optional `python -m app.worker` aus `backend/` für den Quellenabgleich. Backend-Tests laufen mit `python -m unittest discover -s tests`, die Frontend-Prüfung mit `npm run typecheck` und `npm run build`.

## Attribution

This product uses the TMDB API but is not endorsed or certified by TMDB. [TMDB](https://www.themoviedb.org/)

Manga- und Kapitelinformationen für eingebundene Titel stammen von [MangaDex](https://mangadex.org/).

Folgen und Sendetermine von [TVmaze](https://www.tvmaze.com/api) stehen unter [CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/).
