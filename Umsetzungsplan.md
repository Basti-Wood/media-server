# BastiMedia – Architektur- und Umsetzungsplan

Die [Projektbeschreibung](./Projekt_beschreibung.md) dokumentiert das langfristige Ziel. Die [README](./README.md) beschreibt den implementierten Stand und die Einrichtung.

## Aktualisierte Anforderungen

- Ein lokaler Start-Admin richtet BastiMedia ein. Neue Google-Accounts warten auf Freigabe. Ein Admin kann Accounts als Mitglied oder Admin freigeben, bestehende Mitglieder ernennen und Zugänge sperren.
- Eigene Videodateien haben weiterhin Vorrang. Für eingebettete Wiedergabe stehen ausdrücklich freigegebene offizielle Player und autorisierte MP4- oder HLS-Adressen von konfigurierten Video-Ursprüngen bereit.
- Die iPhone-Web-App teilt Bibliothek und Fortschritt mit dem Desktop. Der Zugang zur geplanten Domain wird auf dem Homeserver eingerichtet.

## Automatischer DoodStream-Import

BastiMedia synchronisiert Serienordner aus dem verknüpften DoodStream-Account. Dateien werden über die dokumentierte, authentifizierte Dateiliste gelesen. Bereits angelegte Folgen behalten ihre Identität und ihren Fortschritt. Die Wiedergabe nutzt den Player des Anbieters. Einrichtung und unterstützte Dateinamen stehen in der [README](./README.md#serien-aus-doodstream-importieren).

## Automatische Quellen und Cover

MangaDex-Titellinks verbinden den Kapitelabgleich direkt mit einem Titel. TVmaze-Serienlinks ergänzen Folgen und Sendetermine. URL-Vorlagen für freigegebene Hosts prüfen nummerierte Seiten täglich zur Uhrzeit des jeweiligen Titels in Luxemburg. Eigene Cover werden in der Bibliothek angezeigt. [Einrichtung](./README.md#einen-titel-per-link-verfolgen)

## Planung und Quellenrecherche vom 7. Dezember 2026

Die folgenden Abschnitte halten die ursprüngliche Planung fest.

## Erste nutzbare Version

- Ein privater Account, ein dunkles Dashboard mit **Weitermachen** und **Neue Inhalte**, eine Bibliothek sowie Suche über die eigenen Medien und die eingebundenen Kataloge.
- Serien, Anime und Filme können als eigene Videodatei pro Folge oder als externer Titel- beziehungsweise Folgenlink hinzugefügt werden. In der Oberfläche steht **Eigener Upload** oder **Externer Link** an der jeweiligen Quelle. Für dieselbe Folge wird die passende eigene Datei standardmäßig ausgewählt. Externe Links bleiben über die Quellenauswahl erreichbar. In der Bibliothek lassen sich eigene Uploads separat filtern. Bei gleichem Status stehen eigene Uploads in den Quellenansichten zuerst.
- Web und Light Novels kommen als eigene EPUB-Dateien in die Bibliothek. Der Reader übernimmt Titel, Autor, Cover und Inhaltsverzeichnis aus der Datei und speichert die genaue Lesestelle als EPUB CFI. Lesen und Fortsetzen funktionieren mit demselben Account auf allen Geräten.
- **NEU** steht ab der ersten Version auf den Covern. Der Abschnitt „Neue Inhalte“ verwendet dieselben Daten. Die iPhone-Ansicht wird als installierbare Web-App mit derselben Bibliothek, denselben Uploads und demselben Fortschritt ausgeliefert.
- Das Design verwendet einen nachtblauen Hintergrund, dunkelblaugraue Flächen und eine gedämpfte blaue Hauptfarbe. Als Entwurf dienen `#0B1220` für den Hintergrund, `#243A55` für primäre Flächen und `#89A8C6` für aktive Elemente. Auf dem iPhone erhält die App eine untere Navigation.

## Recherche zu den Medienquellen

Anbieterbedingungen und öffentlich auffindbare Schnittstellen wurden geprüft. Ein Kalender oder eine Liste neuer Kapitel beschreibt zunächst die jeweilige Website. Die tatsächliche Verfügbarkeit eines konkreten Releases wird pro Quelle und Sprache erfasst.

| Quelle | Befund und Verwendung |
| --- | --- |
| AniWorld | Der Anbieter veröffentlicht einen Kalender mit ungefähren Terminen und untersagt automatisierte Zugriffe in seinen Bedingungen. Für die erste Version ist ein manuell hinterlegter Folgenlink mit manuellem Fortschritt vorgesehen. [Bedingungen und Kalender](https://aniworld.to/nutzungsbedingungen) |
| SerienStream | Die Seite bietet einen Kalender. Die Bedingungen untersagen automatisierte Zugriffe. BastiMedia öffnet einen hinterlegten Folgenlink im Browser und bietet die manuelle Fortschrittsverwaltung an. [Startseite und Kalender](https://serienstream.to/) · [Bedingungen](https://serienstream.to/nutzungsbedingungen) |
| Asura Scans | Es gibt eine öffentliche Liste neuer Kapitel. Die Bedingungen verlangen eine Zustimmung für Scraping oder Kopieren. Asura ist die bevorzugte externe Comicquelle, sobald das Werk und der Kapitellink verknüpft sind. Ein automatischer Abgleich setzt eine freigegebene Schnittstelle voraus. [Kapitelübersicht](https://asurascans.com/comics/) · [Bedingungen](https://asurascans.com/terms-of-service/) |
| MangaDex | Die dokumentierte öffentliche API ist der erste Kandidat für automatische Kapitelupdates. Das Projekt verlangt Quellennennung und bei einem integrierten Reader zusätzlich die Nennung der Scanlation-Gruppen und die Berücksichtigung von Entfernungsanfragen. Für Version 1 sind Kapitelabgleich und Links für geeignete Titel vorgesehen. [API und Nutzungsbedingungen](https://gitlab.com/mangadex-pub/mangadex-api-docs/-/blob/main/index.md) · [Kapiteloptionen](https://gitlab.com/mangadex-pub/mangadex-api-docs/-/blob/main/3-enumerations.md) |
| MangaUpdates | Der Katalog kann über seine API Hinweise auf das Auftauchen eines Titels bei einer Scanlation-Gruppe liefern. Ein solcher Eintrag kann eine Asura-Zuordnung vorschlagen. Die tatsächliche Kapitelverfügbarkeit wird weiterhin anhand einer bestätigten Quelle erfasst. Quellenangabe, Caching und Anfragelimits einplanen. [MangaUpdates API](https://mangaupdates.apidocumentation.com/) |
| MangaK.io | Letzter Fallback als selbst hinterlegter Link. Eine öffentliche API, ein RSS-Feed und eine genehmigte Einbettung ließen sich in der Recherche nicht bestätigen. [Anbieterseite](https://mangak.io/) |
| MANGA Plus, WEBTOON, MangaToon | Weitere externe Kandidaten mit eigenen Katalogen für Manga, Manhwa beziehungsweise Manhua. Ein konkretes Werk kann auf seiner verfügbaren Titelseite verknüpft werden. [MANGA Plus](https://mangaplus.shueisha.co.jp/faq/eng/) · [WEBTOON Originals](https://www.webtoons.com/en/originals) · [MangaToon](https://mangatoon.mobi/) |

Für AniWorld, SerienStream, Asura und MangaK blieben eine öffentliche API, ein RSS-Feed, eine freigegebene Einbettung und eine Schnittstelle für die Fortschrittssynchronisierung in den geprüften Unterlagen unbelegt. Die dazu gespeicherten Links lassen sich in der Bibliothek bearbeiten, falls ein Anbieter sie ändert. Ein externer Folgen- oder Kapitellink wird vom Browser geöffnet. BastiMedia speichert die Auswahl und bietet „Fortschritt ändern“ sowie „Als gesehen/gelesen markieren“ in der eigenen Oberfläche an.

## Quellenpriorität und Asura-Wechsel

1. Für jede Folge gilt die Reihenfolge **eigener Upload → bestätigte externe Quelle**. Die Auswahl erfolgt pro Release. Eine lokal vorhandene Folge 1 kann neben einer nur extern verfügbaren Folge 2 stehen.
2. Für Comics gelten nach eigenen Quellen **Asura → weitere geeignete Quellen → MangaK.io**. Zu einer Quelle gehören externe Werk-ID, Kapitel-ID oder Kapitel-URL, Übersetzungssprache und beobachtete Verfügbarkeit.
3. Sobald Asura einem bestehenden Werk eindeutig zugeordnet ist und das benötigte Kapitel in der gewählten Sprache hat, wird Asura automatisch zur Standardquelle dafür. Im ersten Schritt kann die Zuordnung mit einem eingefügten Link und der Kapitelnummer bestätigt werden. Ein späterer freigegebener Adapter kann identifizierte Releases selbst zuordnen. Mehrdeutige Treffer erscheinen als Vorschlag.
4. Eine interne Werk- und Release-ID hält Bibliothek, Status, Verbrauch und Verlauf zusammen. Die genaue Position innerhalb einer fremden Übersetzung bleibt bei ihrer Quelle gespeichert. Beim Wechsel startet der Reader oder Link am bereits zugeordneten Kapitel, bei derselben Ausgabe am gespeicherten Abschnitt.

## NEU und geräteübergreifender Fortschritt

Ein Badge zählt verfügbare, ungesehene Folgen oder ungelesene Kapitel, die seit Beginn der Verfolgung hinzugekommen sind. Das kann ein neuer fertiger Upload, ein als neu hinterlegtes Release oder ein von einem erlaubten Provider bestätigtes Release sein. Eine geplante Ausstrahlung erhält den Kalenderstatus **Angekündigt**. Der bestehende Katalog bildet beim ersten Import den Ausgangsbestand. Alternative Links und Übersetzungen derselben Folge oder desselben Kapitels teilen sich dessen Release-ID.

Die Zählung verwendet pro Release ein serverseitig gespeichertes Erledigt-Datum. Abschließen oder manuelles Markieren aktualisiert alle Ansichten. Der Player speichert Zeit und Dauer, der EPUB-Reader CFI und Kapitelfortschritt. Bei gleichzeitig geöffneten Geräten schützen versionierte Updates neuere Positionen vor einer verspäteten Speicherung aus der älteren Sitzung. Ein explizites Zurücksetzen ist eine eigene Änderung.

## Metadaten

| Einsatz | Wahl |
| --- | --- |
| Filme, Serien und Anime | **TMDB** für Titel, Poster und Episodenstruktur. Der Schlüssel liegt auf dem Server. Die private Nutzung erfolgt mit Quellenangabe. TMDB-Termine dienen der Planung. [FAQ und Attribution](https://developer.themoviedb.org/docs/faq) · [Titelsuche](https://developer.themoviedb.org/docs/finding-data) |
| Episodentermine | **TVmaze** ist eine optionale Ergänzung für Serien, deren externe IDs eindeutig zugeordnet werden können. Attribution und Lizenz CC BY-SA beachten. [TVmaze API](https://www.tvmaze.com/api) |
| Manga, Manhwa und Manhua | **MangaDex** für passende Titel und Kapitel in verfügbaren Sprachen. Eigene Metadaten und manuelle Korrekturen bleiben Bestandteil der Bibliothek. [MangaDex API](https://gitlab.com/mangadex-pub/mangadex-api-docs) |
| EPUB | EPUB-Metadaten bilden die Grundlage. Bei vorhandener ISBN kann **Open Library** punktuell Autor oder Cover ergänzen. [Open Library API](https://openlibrary.org/developers/api) |

AniList bleibt eine spätere Option nach Prüfung der konkreten Nutzung. Die Bedingungen beschränken den Einsatz in konkurrierenden Anime- und Manga-Trackern sowie die Nutzung als Datenspeicher. [AniList-Nutzungsbedingungen](https://docs.anilist.co/guide/terms-of-use)

## Architektur und Betrieb

- **Anwendung.** Next.js, TypeScript und Tailwind für die responsive Oberfläche. FastAPI mit SQLAlchemy und Alembic für REST-API und Migrationen. PostgreSQL für Katalog, Sessions und Nutzerzustand. Docker Compose startet Web-App, API, Datenbank und einen einzelnen Update-Worker aus derselben Backend-Codebasis. Ein HTTPS-Ursprung für Oberfläche und API hält Sessions und Dateizugriff zusammen.
- **Datenmodell.** `Media` und `Release` halten kanonische Werk- und Release-Daten. `ReleaseSource` und externe IDs ordnen Uploads und Quellen inklusive Sprache zu. `LibraryEntry`, `Progress` und `CompletedRelease` gehören dem Account. Anbieter werden über Adapter für Katalog, Metadaten und Releases angebunden. Ein Worker prüft ausschließlich unterstützte Schnittstellen in konfigurierbaren Intervallen und speichert Release-Änderungen idempotent.
- **Dateien.** Private Uploads liegen in einem persistenten Volume. Die API autorisiert sowohl Uploads als auch Abrufe und unterstützt Byte-Range-Anfragen für die Video-Wiedergabe. Als erstes Videoformat ist MP4 mit H.264/AAC vorgesehen. EPUBs werden auf Größe, Archivstruktur und aktive Inhalte geprüft und mit isoliertem Reader angezeigt. Die Authentifizierung gilt auch für Cover und Begleitdateien. [Safari-Medienformate](https://developer.apple.com/library/archive/documentation/AppleApplications/Reference/SafariWebContent/)
- **Ein Account.** Zwei Wege zur Auswahl. „Mit Google anmelden“ über OpenID Connect bindet genau eine freigegebene Google-Identität an die App. Alternativ sichert ein Passwort plus Google-Authenticator-Code den lokalen Account. Die Web-App verwendet serverseitige Sitzungen. Zugangsdaten werden bei der Einrichtung über die Serverkonfiguration gesetzt. [Google OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect) · [Google Authenticator](https://support.google.com/accounts/answer/1066447)
- **iPhone.** Die erste Version läuft im Browser und lässt sich über Safari als Web-App zum Home-Bildschirm hinzufügen. Für eine spätere native App bleibt dieselbe API nutzbar. Player, Reader, manueller Fortschritt und Google-Anmeldung werden in der installierten Ansicht geprüft. [Apple-Anleitung](https://support.apple.com/en-ie/guide/iphone/iphea86e5236/27/ios/27)
- **Homeserver.** `jf.bastiwood.com` ist der gewünschte Kandidat. Basis-URL und Callback bleiben konfigurierbar, bis Subdomain und Tunnel-Route geklärt sind. Große Video-Uploads und Videolieferung werden zunächst im LAN oder über einen privaten VPN-Zugang geplant. Die konkrete Remote-Route hängt vom Cloudflare-Tarif und dessen Upload- und CDN-Bedingungen ab. [Cloudflare Upload-Grenzen](https://developers.cloudflare.com/support/troubleshooting/http-status-codes/4xx-client-error/error-413/) · [Cloudflare-Dienstbedingungen](https://www.cloudflare.com/en-gb/service-specific-terms-application-services/)

## API für Web-App und iPhone

| Bereich | Geplanter Zugriff |
| --- | --- |
| Dashboard | `GET /api/v1/home` liefert Weitermachen, neue Releases und deren Quellentyp. |
| Bibliothek | `GET /api/v1/library` filtert nach Typ und Status. `GET /api/v1/media/{id}` zeigt Releases und sortierte Quellen. |
| Suche | `GET /api/v1/search` durchsucht den eigenen Katalog und aktivierte Anbieter. Die Ergebnisse enthalten ihre Herkunft und bleiben bei Anbieterausfällen einzeln nutzbar. |
| Fortschritt | `GET` und `PUT /api/v1/releases/{id}/progress` verwenden den Release-Bezug und eine Revision. Ein eigener Status für abgeschlossen hält die NEU-Zählung konsistent. |
| Uploads | `POST /api/v1/uploads` legt eine Datei an. `GET /api/v1/uploads/{id}/content` prüft die Sitzung vor Abruf oder Range-Request. |

## Umsetzung und Abnahme

| Etappe | Prüfergebnis |
| --- | --- |
| 1. Core | Docker-Start, Login für den einzelnen Account, dunkles responsives Dashboard, Werk- und Releasebibliothek, Suche und manuell gespeicherte Links. |
| 2. Dateien und Fortschritt | MP4-Upload, Wiedergabe und Fortsetzen, EPUB-Upload und CFI-Synchronisierung, Wechsel zwischen Desktop und iPhone, Schutz privater Dateien. |
| 3. Quellen und NEU | Folge mit Upload und Link bevorzugt den Upload. Ein neues bestätigtes Kapitel erscheint einmal. Ein Kalendereintrag bleibt „Angekündigt“. Nach dem Abschließen verschwindet das Badge auf beiden Geräten. Nach einer eindeutigen Asura-Zuordnung bleibt der Bibliothekseintrag samt gelesenen Releases erhalten. |
| 4. Erste Auslieferung | Installierbare iPhone-Web-App, Docker- und Backup-Anleitung, Konfiguration für das bestätigte Ziel, Tests für Import, Buchposition, Authentifizierung und Release-Wechsel. |

Die vier Etappen bilden zusammen die erste Veröffentlichung inklusive NEU-Badges. Danach folgen weitere freigegebene Provider, der integrierte Manga-Reader und bei Bedarf eine Browser-Erweiterung oder ein nativer iPhone-Client.
