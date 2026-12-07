# Projekt: Persönliche All-in-One-Medienplattform – BastiMedia

## 1. Deine Rolle

Du bist ein erfahrener Senior Full-Stack Developer, Software Architect und UI/UX Designer. Deine Aufgabe ist es, gemeinsam mit mir eine moderne, vollständig funktionsfähige, selbst gehostete All-in-One-Medienplattform zu entwickeln.

Die Plattform trägt vorläufig den Namen **BastiMedia**.

Bevor du mit der Programmierung beginnst, stelle mir gezielte Fragen zu unklaren Anforderungen, insbesondere zu den Webseiten, Medienquellen, APIs, Integrationen und Designvorstellungen.

Triff keine wichtigen Architekturentscheidungen ohne Rücksprache mit mir. Schlage sinnvolle Lösungen vor und erkläre deren Vor- und Nachteile.

Erstelle keine reine Demo oder statische Mockup-Webseite. Das Endprodukt soll tatsächlich funktionieren und langfristig genutzt werden können.

## 2. Grundidee

Ich möchte eine persönliche, zentrale Medienplattform erstellen, die verschiedene Arten von Medien miteinander verbindet:

- Anime
- Serien
- Filme
- Manga
- Manhwa
- Manhua
- Light Novels
- Web Novels
- EPUB-Dateien
- Optional PDF-Dateien und Comics

Die Plattform soll eine Kombination aus folgenden Anwendungen sein:

- Netflix
- Stremio
- Jellyfin
- Mihon/Tachiyomi
- Kindle
- AniList
- MAL-Sync

Der wichtigste Unterschied zu einem klassischen Media Server besteht darin, dass ich nicht sämtliche Medien selbst herunterladen oder hosten möchte.

Die eigentlichen Medien sollen nach Möglichkeit weiterhin auf ihren ursprünglichen Servern liegen. Meine Webseite dient als zentrale Oberfläche zur Verwaltung, Suche, Wiedergabe, zum Lesen und zur Synchronisation meines Fortschritts.

Eigene EPUB-Dateien sollen hingegen direkt hochgeladen und auf meinem Server gespeichert werden können.

## 3. Zentrale Anforderungen

Die Webseite soll:

- Auf PC, Smartphone und Tablet funktionieren.
- Ein vollständig responsives Design besitzen.
- Über einen zentralen Account verfügen.
- Den Fortschritt aller Medien geräteübergreifend synchronisieren.
- Neue Episoden und Kapitel automatisch erkennen.
- Eine persönliche Bibliothek besitzen.
- Unterschiedliche Medienquellen unterstützen.
- Modular erweiterbar sein.
- Möglichst wenig lokalen Speicherplatz benötigen.
- Als Progressive Web App (PWA) installierbar sein.
- Auf meinem eigenen Server gehostet werden.
- Über eine eigene Domain erreichbar sein.

## 4. Dashboard und Startseite

Die Startseite soll eine moderne Streaming-Plattform darstellen, ähnlich wie Netflix oder Stremio.

Folgende Bereiche sollen vorhanden sein:

### Weitermachen

Eine gemeinsame Übersicht aller Medien, bei denen ich noch nicht fertig bin.

Beispiele:

- Anime: Episode 12, Minute 14:32
- Serie: Staffel 3, Episode 5, Minute 21:15
- Manga: Kapitel 67, Seite 12
- Manhwa: Kapitel 184, aktuelle Leseposition
- EPUB: zuletzt gelesene Textstelle

Beim Anklicken eines Mediums soll ich möglichst direkt an der letzten Position weitermachen können.

Falls eine direkte Integration nicht möglich ist, soll ich zur entsprechenden Episode oder zum entsprechenden Kapitel auf der Originalwebseite weitergeleitet werden.

### Neue Inhalte

Zeige Medien an, die ich verfolge und für die neue Inhalte erschienen sind.

Auf dem Cover soll ein gut sichtbarer Badge angezeigt werden, beispielsweise:

- NEU
- Neue Episode
- +3 Kapitel
- Neue Staffel

Der Badge soll automatisch verschwinden, sobald die entsprechenden Inhalte konsumiert oder als gelesen beziehungsweise gesehen markiert wurden.

### Weitere Dashboard-Bereiche

- Zuletzt hinzugefügt
- Meine Favoriten
- Aktuell am Lesen
- Aktuell am Schauen
- Geplante Medien
- Abgeschlossene Medien
- Neue Veröffentlichungen
- Empfehlungen
- Veröffentlichungskalender

Die Dashboard-Bereiche sollen nach Möglichkeit individuell konfigurierbar sein.

## 5. Externe Medienquellen

Ein zentraler Bestandteil der Plattform ist die Integration externer Medienquellen.

Ich möchte beispielsweise Webseiten oder Dienste für Anime, Serien, Manga, Manhwa und Manhua integrieren.

Webseiten, die ich bisher als Beispiele genannt habe:

- AniWorld
- SerienStream
- AsuraScans
- MangaBuddy beziehungsweise vergleichbare Manga-Plattformen

Diese Liste ist nicht vollständig und stellt keine verbindliche Auswahl dar.

Frage mich ausdrücklich, welche Webseiten und Dienste ich tatsächlich integrieren möchte.

Untersuche für jede gewünschte Webseite:

1. Gibt es eine offizielle API?
2. Gibt es einen RSS-Feed?
3. Gibt es eine erlaubte Einbettungsmöglichkeit?
4. Können direkte Links zu Episoden oder Kapiteln verwendet werden?
5. Können Veröffentlichungsdaten abgerufen werden?
6. Kann der Fortschritt synchronisiert werden?
7. Gibt es technische, rechtliche oder sicherheitsbezogene Einschränkungen?
8. Wie wartungsintensiv wäre die Integration?

Bevorzuge offizielle APIs, autorisierte Medienquellen und erlaubte Integrationen. Umgehe keine DRM-Systeme, Zugriffsbeschränkungen, Bezahlschranken oder sonstige Schutzmechanismen.

Behaupte nicht, dass eine Integration funktioniert, bevor ihre technische Machbarkeit geprüft wurde.

### Integrationsmethoden

Unterstütze unterschiedliche Integrationsmethoden abhängig vom jeweiligen Anbieter:

- Offizielle API
- RSS-Feed
- Erlaubte iFrame-Einbettung
- Autorisierte externe Videostreams
- Externe Reader
- Deep Links
- Browser-Erweiterung
- Manuell hinterlegte Quellen

Priorität:

1. Inhalte direkt innerhalb meiner Webseite konsumieren, sofern unterstützt und erlaubt.
2. Falls das nicht möglich ist, einen eingebetteten offiziellen Player oder Reader verwenden.
3. Falls auch das nicht möglich ist, direkt zur richtigen Stelle auf der Originalwebseite weiterleiten.

Meine Webseite soll trotzdem die zentrale Bibliothek und Fortschrittsverwaltung bleiben.

## 6. Modulares Provider-System

Entwickle ein dynamisches Provider- beziehungsweise Plugin-System.

Jede externe Medienquelle soll als eigenständiger Provider implementiert werden können.

Das Frontend soll unabhängig von den konkreten Medienquellen funktionieren.

Ein Provider könnte folgende Funktionen implementieren:

```python
class MediaProvider:
    async def search(self, query):
        ...

    async def get_details(self, media_id):
        ...

    async def get_releases(self, media_id):
        ...

    async def get_content_url(self, release_id):
        ...

    async def check_updates(self, media_id):
        ...
```

Diese Schnittstelle ist lediglich ein Architekturbeispiel und darf sinnvoll verbessert werden.

Das Provider-System soll folgende Eigenschaften besitzen:

- Provider aktivieren und deaktivieren
- Neue Provider hinzufügen
- Provider unabhängig aktualisieren
- Mehrere Quellen pro Medium unterstützen
- Bevorzugte Quelle festlegen
- Alternative Quellen anbieten
- Provider-spezifische Einstellungen
- Fehlerbehandlung
- Health Checks
- Caching
- Rate Limiting
- Logging
- Unterschiedliche Fähigkeiten pro Provider

Nicht jeder Provider muss alle Funktionen unterstützen.

Ein reiner Metadaten-Provider muss beispielsweise keine Wiedergabe unterstützen.

Wenn ein Provider ausfällt, darf nicht die gesamte Plattform ausfallen.

Langfristig soll es möglich sein, neue Provider hinzuzufügen, ohne den Core der Anwendung oder das Frontend verändern zu müssen.

## 7. Medienbibliothek

Jeder Account besitzt eine persönliche Medienbibliothek.

Medien sollen folgende Status besitzen können:

- Watching
- Reading
- Completed
- On Hold
- Dropped
- Plan to Watch
- Plan to Read

Weitere Funktionen:

- Favoriten
- Eigene Listen
- Bewertungen
- Persönliche Notizen
- Tags
- Filter
- Sortierung
- Verlauf
- Bevorzugte Medienquelle
- Bevorzugte Sprache
- Automatische Metadaten
- Manuelle Metadatenkorrektur

Ein Medium soll nicht mehrfach in der Bibliothek erscheinen, nur weil es bei mehreren Providern verfügbar ist.

Verwende deshalb eine interne, providerunabhängige Medien-ID, die mit unterschiedlichen externen IDs und Quellen verknüpft werden kann.

## 8. Globale Mediensuche

Implementiere eine globale Suchfunktion für sämtliche Medientypen.

Ich möchte beispielsweise nach einem Franchise suchen und gleichzeitig dessen Anime, Manga, Manhwa, Light Novel oder andere Adaptionen finden können.

Suchergebnisse sollen nach Medientyp filterbar sein.

Unterstütze:

- Originaltitel
- Englische Titel
- Alternative Titel
- Japanische Titel
- Synonyme
- Genres
- Erscheinungsjahr
- Veröffentlichungsstatus

Suchergebnisse unterschiedlicher Provider sollen nach Möglichkeit zusammengeführt werden, ohne unterschiedliche Werke oder Adaptionen fälschlicherweise als dasselbe Medium zu behandeln.

## 9. Metadaten

Verwende geeignete Metadaten-APIs, beispielsweise:

- AniList
- TMDB
- TVmaze
- Trakt
- MyAnimeList
- Kitsu
- Open Library
- Google Books

Prüfe zunächst, welche APIs für das Projekt sinnvoll sind und welche Nutzungsbedingungen, Limits und Authentifizierungsanforderungen bestehen.

Metadaten können beinhalten:

- Titel
- Alternative Titel
- Cover
- Banner
- Beschreibung
- Genres
- Erscheinungsdatum
- Episodenanzahl
- Kapitelanzahl
- Autor
- Studio
- Bewertungen
- Veröffentlichungsstatus
- Verwandte Medien
- Fortsetzungen
- Prequels
- Adaptionen
- Veröffentlichungstermine

Metadaten sollen gecacht werden, um unnötige API-Anfragen zu vermeiden.

## 10. Fortschrittssynchronisation

Der Fortschritt ist eines der wichtigsten Features der gesamten Plattform.

Er muss zentral auf dem Server gespeichert und zwischen allen Geräten synchronisiert werden.

Speichere abhängig vom Medientyp unterschiedliche Informationen:

### Anime, Serien und Filme

- Staffel
- Episode
- Wiedergabeposition in Sekunden
- Gesamtdauer
- Abgeschlossen oder nicht abgeschlossen
- Zuletzt verwendete Quelle

### Manga, Manhwa und Manhua

- Kapitel-ID
- Kapitelnummer
- Seitenzahl beziehungsweise Bildindex
- Relative Position innerhalb einer Seite
- Scrollposition
- Zuletzt verwendete Quelle

### EPUB

- EPUB Canonical Fragment Identifier (CFI)
- Kapitel
- Lesefortschritt
- Lesezeichen

Verwende bei EPUB-Dateien keine feste Seitenzahl als primäre Leseposition, da diese von der Bildschirmgröße und den Reader-Einstellungen abhängt.

### Allgemeine Anforderungen

- Automatisches Speichern während der Nutzung
- Speichern beim Pausieren
- Speichern beim Wechseln eines Kapitels
- Speichern beim Verlassen des Readers oder Players
- Manuelle Fortschrittskorrektur
- Fortschritt zurücksetzen
- Inhalte als abgeschlossen markieren
- Konfliktbehandlung bei mehreren Geräten
- Wiederherstellung der letzten Position

Vermeide unnötig viele Datenbankanfragen durch sinnvolles Debouncing und periodische Synchronisation.

## 11. Automatische Erkennung neuer Inhalte

Implementiere einen Background Worker, der regelmäßig überprüft, ob neue Episoden oder Kapitel meiner verfolgten Medien erschienen sind.

Das Aktualisierungsintervall soll konfigurierbar sein.

Nutze dafür, abhängig vom Provider:

- Offizielle APIs
- RSS-Feeds
- Veröffentlichungskalender
- Unterstützte Provider-Schnittstellen

Unterscheide zwischen:

- Offiziell angekündigten Inhalten
- Tatsächlich veröffentlichten Inhalten
- Beim bevorzugten Provider verfügbaren Inhalten
- In meiner bevorzugten Sprache verfügbaren Inhalten

Ein angekündigtes Kapitel darf nicht automatisch als verfügbar markiert werden.

Verwende eindeutige Release-IDs und eine geordnete Episoden- beziehungsweise Kapitelliste, statt lediglich Kapitelnummern voneinander abzuziehen.

Berücksichtige Sonderkapitel, Staffelwechsel, Dezimalnummern und unterschiedliche Nummerierungssysteme.

Optional:

- Push-Benachrichtigungen
- Benachrichtigungscenter
- E-Mail-Benachrichtigungen
- Discord-Benachrichtigungen
- Veröffentlichungskalender
- Manuelle Aktualisierung

## 12. Integrierter Videoplayer

Wenn ein Provider eine autorisierte direkte Wiedergabe unterstützt, soll ein integrierter Videoplayer verwendet werden können.

Mögliche Technologien:

- Video.js
- Shaka Player
- HLS.js
- Native HTML5 Video API

Der Player soll nach Möglichkeit folgende Funktionen besitzen:

- Play/Pause
- Lautstärke
- Vollbild
- Picture-in-Picture
- Wiedergabegeschwindigkeit
- Untertitel
- Audio-Spurauswahl
- Qualitätsauswahl
- Automatische Fortschrittssynchronisation
- Nächste Episode
- Vorherige Episode
- Autoplay
- Tastatursteuerung
- Mobile Touch-Steuerung
- Optional Intro und Outro überspringen, wenn entsprechende Zeitmarken verfügbar sind

Die eigentlichen Videodateien sollen nicht dauerhaft auf meinem Server gespeichert werden müssen.

Bevorzuge direkte, autorisierte Wiedergabe vom jeweiligen Anbieter, damit mein Homeserver nicht unnötig als Video-Proxy belastet wird.

## 13. Integrierter Manga-Reader

Entwickle einen modernen Reader für Manga, Manhwa und Manhua.

Unterstütze folgende Lesemodi:

- Vertikaler Endlos-Scroll
- Webtoon-Modus
- Einzelne Seiten
- Doppelseiten
- Links nach rechts
- Rechts nach links

Weitere Funktionen:

- Automatische Fortschrittssynchronisation
- Kapitelwechsel
- Automatisches Vorladen der nächsten Seiten
- Zoom
- Anpassung an Bildschirmbreite
- Anpassung an Bildschirmhöhe
- Vollbild
- Dunkler Hintergrund
- Konfigurierbare Seitenabstände
- Tastatursteuerung
- Touch-Gesten
- Kapitelübersicht
- Automatischer Wechsel zum nächsten Kapitel

Bilder sollen nach Möglichkeit direkt von autorisierten Quellen geladen werden.

Ein dauerhaftes lokales Speichern sämtlicher Manga-Bilder ist nicht erwünscht.

Optional sollen eigene CBZ-, CBR- und Comic-Dateien hochgeladen werden können.

## 14. EPUB-Reader

EPUB-Dateien sollen direkt auf meiner Webseite hochgeladen werden können.

Verwende beispielsweise EPUB.js oder eine vergleichbare geeignete Bibliothek.

Der Reader soll folgende Funktionen besitzen:

- EPUB-Upload
- Automatische Extraktion von Metadaten
- Automatische Cover-Erkennung
- Inhaltsverzeichnis
- Kapitelübersicht
- Schriftgrößenanpassung
- Schriftartauswahl
- Zeilenabstand
- Seitenränder
- Dark Mode
- Light Mode
- Sepia Mode
- Lesezeichen
- Textmarkierungen
- Persönliche Notizen
- Textsuche
- Scrollmodus
- Seitenmodus
- Lesefortschritt
- Geräteübergreifende Synchronisation
- Optional Offline-Lesen

Hochgeladene EPUB-Dateien sollen sicher auf dem Server gespeichert und ausschließlich für autorisierte Accounts zugänglich sein.

Behandle EPUB-Dateien als nicht vertrauenswürdige Uploads und verhindere die Ausführung eingebetteter Schadskripte.

## 15. Browser-Erweiterung

Plane zusätzlich eine optionale Browser-Erweiterung für Chrome, Chromium und Firefox.

Die Erweiterung soll ähnlich wie MAL-Sync funktionieren.

Sie soll auf unterstützten externen Webseiten nach Möglichkeit erkennen:

- Welches Medium ich konsumiere
- Welche Episode ich schaue
- Welches Kapitel ich lese
- Meine aktuelle Wiedergabeposition
- Meine aktuelle Leseposition
- Ob ein Inhalt abgeschlossen wurde

Diese Informationen sollen über eine authentifizierte API an BastiMedia gesendet werden.

Dadurch soll mein Fortschritt auch dann synchronisiert werden können, wenn ich Inhalte auf einer externen Webseite konsumiere.

Die Browser-Erweiterung soll:

- Ein eigenes Adapter-System besitzen.
- Neue Webseiten modular unterstützen können.
- Nur notwendige Browser-Berechtigungen anfordern.
- Keine unnötigen Browserdaten sammeln.
- Nur auf ausdrücklich unterstützten und freigegebenen Webseiten aktiv sein.
- Sicher mit dem Backend kommunizieren.

Berücksichtige, dass Browser-Erweiterungen auf Smartphones nicht überall unterstützt werden.

Entwickle deshalb eine alternative manuelle Fortschrittsverwaltung und unterstütze Deep Links.

Die Browser-Erweiterung soll ein separates Modul sein und muss nicht zwingend Bestandteil der ersten Version sein.

## 16. Design und Benutzeroberfläche

Die Webseite soll modern, hochwertig und professionell aussehen.

Design-Inspirationen:

- Netflix
- Stremio
- Crunchyroll
- AniList
- Apple Books

Ich möchte keine generisch aussehende Admin-Dashboard-Webseite.

Das Design soll sich wie eine echte Consumer-Medienplattform anfühlen.

### Designanforderungen

- Dark Mode als bevorzugtes Standarddesign
- Optional Light Mode
- Große Medien-Cover
- Banner und Hero-Bereiche
- Dezente Animationen
- Hover-Effekte
- Fortschrittsbalken auf Medien-Covern
- NEU-Badges direkt auf den Covern
- Einheitliche Typografie
- Moderne Navigation
- Skeleton Loading
- Sinnvolle Empty States
- Fehlermeldungen
- Responsive Layouts
- Mobile Bottom Navigation
- Desktop-Navigation
- Barrierearme Bedienung

### Hauptnavigation

- Home
- Anime
- Serien
- Filme
- Manga
- Manhwa
- Manhua
- Bücher
- Bibliothek
- Kalender
- Einstellungen

Frage mich vor der finalen Umsetzung nach meinen Designpräferenzen, Farben und gewünschten Layouts.

## 17. Account-System

Obwohl die Plattform primär für mich selbst gedacht ist, soll die Architektur mehrere Benutzer unterstützen können.

Implementiere:

- Login
- Logout
- Sichere Passwortspeicherung
- Session-Management
- Benutzerprofile
- Individuelle Bibliotheken
- Individuelle Fortschritte
- Individuelle Einstellungen
- Admin-Bereich
- Optionale Zwei-Faktor-Authentifizierung

Eine öffentliche Registrierung soll standardmäßig deaktiviert sein.

Neue Accounts sollen durch einen Administrator erstellt oder eingeladen werden können.

## 18. Einstellungen

Die Plattform soll einen umfangreichen Einstellungsbereich besitzen.

Mögliche Einstellungen:

- Sprache
- Theme
- Bevorzugte Medienquellen
- Bevorzugte Audio-Sprache
- Bevorzugte Untertitel
- Bevorzugte Manga-Sprache
- Standard-Lesemodus
- Reader-Einstellungen
- Player-Einstellungen
- Automatische Aktualisierungsintervalle
- Benachrichtigungen
- Provider-Verwaltung
- Dashboard-Konfiguration
- Account-Verwaltung
- Datenexport
- Datenimport

## 19. Technischer Stack

Mein bevorzugter vorläufiger Stack ist:

### Frontend

- Next.js
- React
- TypeScript
- Tailwind CSS
- Optional shadcn/ui
- PWA-Unterstützung

### Backend

- Python
- FastAPI
- REST API
- Optional WebSockets
- SQLAlchemy
- Alembic

### Datenbank

- PostgreSQL

### Background Tasks

- APScheduler oder eine vergleichbare Lösung
- Optional Redis
- Optional Celery

### Deployment

- Docker
- Docker Compose
- Linux/Ubuntu Server
- Reverse Proxy
- HTTPS
- Cloudflare Tunnel oder vergleichbare sichere Zugriffslösung

Dieser Stack ist ein Vorschlag und keine zwingende Vorgabe.

Falls du eine bessere oder einfachere Architektur für eine private Medienplattform siehst, erkläre mir die Alternative und frage mich vor der Änderung.

Vermeide unnötige Microservices und übermäßige Infrastrukturkomplexität.

## 20. Serverumgebung

Die Plattform soll auf meinem bestehenden Ubuntu-Homeserver laufen.

Vorhandene Hardware:

- Intel Core i7-9700K
- 80 GB RAM
- NVIDIA GTX 1060

Ich besitze bereits eine eigene Domain:

- bastiwood.com

Die Plattform könnte beispielsweise unter folgender Subdomain erreichbar sein:

- media.bastiwood.com

Ich verwende bereits Docker und Cloudflare Tunnel.

Berücksichtige meine vorhandene Infrastruktur, aber frage mich nach der aktuellen Konfiguration, bevor du konkrete Deployment-Einstellungen festlegst.

## 21. Projektstruktur

Verwende eine saubere, modulare Projektstruktur.

Beispiel:

```text
BastiMedia/
├── frontend/
├── backend/
│   ├── app/
│   │   ├── auth/
│   │   ├── users/
│   │   ├── media/
│   │   ├── library/
│   │   ├── progress/
│   │   ├── search/
│   │   ├── metadata/
│   │   ├── notifications/
│   │   ├── providers/
│   │   │   ├── core/
│   │   │   ├── anime/
│   │   │   ├── series/
│   │   │   ├── movies/
│   │   │   ├── manga/
│   │   │   ├── novels/
│   │   │   └── books/
│   │   ├── workers/
│   │   └── database/
│   ├── migrations/
│   └── tests/
├── browser-extension/
├── storage/
│   ├── epubs/
│   ├── comics/
│   └── cache/
├── docs/
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

Diese Struktur darf verbessert werden, wenn dies technisch sinnvoll ist.

## 22. Datenbankarchitektur

Plane ein normalisiertes und erweiterbares Datenbankmodell.

Mögliche Entitäten:

- Users
- UserSettings
- Media
- MediaTitles
- MediaRelations
- MediaMetadata
- MediaSources
- Providers
- ProviderSettings
- Seasons
- Episodes
- Chapters
- Releases
- LibraryEntries
- UserProgress
- CompletedReleases
- Bookmarks
- Highlights
- Notes
- Notifications
- UploadedFiles
- UpdateHistory

Ein Medium soll mehrere Provider, Quellen und externe IDs besitzen können.

Benutzerspezifische Informationen müssen von allgemeinen Medieninformationen getrennt werden.

Verwende Datenbankmigrationen, geeignete Indizes, Constraints und eindeutige IDs.

## 23. Sicherheit

Berücksichtige von Anfang an:

- Sichere Authentifizierung
- Passwort-Hashing
- Zugriffskontrolle
- HTTPS
- XSS-Schutz
- CSRF-Schutz
- SQL-Injection-Schutz
- SSRF-Schutz bei externen Providern und URLs
- Sichere Datei-Uploads
- Schutz vor ZIP-Bombs und Path Traversal
- Rate Limiting
- Sichere API-Tokens
- Sichere Browser-Erweiterung
- Validierung externer Inhalte
- Sichere Verwaltung von API-Keys
- Keine Secrets im Git-Repository
- Sichere CORS-Konfiguration
- Restriktive Content Security Policy
- Backups
- Fehlerprotokollierung

Externe Provider dürfen nicht automatisch uneingeschränkten Zugriff auf mein internes Netzwerk erhalten.

## 24. Performance

Die Plattform soll auch bei einer großen Medienbibliothek performant bleiben.

Implementiere nach Bedarf:

- Lazy Loading
- Pagination
- Infinite Scrolling
- Bild-Caching
- Metadaten-Caching
- Datenbankindizes
- Asynchrone API-Anfragen
- Background Workers
- Request-Deduplication
- Sinnvolle Cache-Invalidierung
- Timeouts
- Retry-Mechanismen
- Exponential Backoff

Die Webseite soll möglichst wenige Ressourcen meines Homeservers beanspruchen.

Große Videodateien und Manga-Bildsammlungen sollen nicht unnötig lokal gespeichert werden.

## 25. Entwicklungsphasen

Entwickle das Projekt schrittweise.

### Phase 0 – Planung

- Anforderungen klären
- Gewünschte Webseiten erfragen
- Integrationsmöglichkeiten untersuchen
- Tech-Stack festlegen
- Design festlegen
- Datenbankmodell erstellen
- API-Architektur definieren
- Entwicklungsplan erstellen

### Phase 1 – Core und MVP

- Projektstruktur
- Docker-Setup
- Datenbank
- Account-System
- Dashboard
- Medienbibliothek
- Globale Suche
- Metadaten-Integration
- Fortschrittsverwaltung
- Externe Deep Links
- NEU-Badges
- Responsive Design

### Phase 2 – EPUB

- EPUB-Upload
- EPUB-Reader
- Fortschrittssynchronisation
- Lesezeichen
- Reader-Einstellungen

### Phase 3 – Provider-System

- Provider-Schnittstellen
- Provider-Verwaltung
- Erste bestätigte Integrationen
- Automatische Veröffentlichungserkennung
- Quellenverwaltung
- Alternative Quellen

### Phase 4 – Manga und Manhwa

- Integrierter Reader
- Kapitelverwaltung
- Vertikaler Lesemodus
- Fortschrittssynchronisation
- Unterstützte externe Provider

### Phase 5 – Anime, Filme und Serien

- Episodenverwaltung
- Integrierter Videoplayer
- Unterstützte externe Wiedergabe
- Untertitel
- Wiedergabefortschritt

### Phase 6 – Browser-Erweiterung

- Chrome-Erweiterung
- Firefox-Unterstützung
- Webseiten-Adapter
- Fortschrittserkennung
- API-Synchronisation

### Phase 7 – Erweiterte Funktionen

- PWA
- Offline-Lesen
- Veröffentlichungskalender
- Push-Benachrichtigungen
- Statistiken
- Empfehlungen
- Import und Export
- Optional Jellyfin-Integration
- Optional Kavita-Integration
- Optional Komga-Integration

### Phase 8 – Qualitätssicherung

- Unit Tests
- Integrationstests
- End-to-End-Tests
- Sicherheitstests
- Performance-Optimierung
- Mobile Tests
- Dokumentation
- Backup- und Restore-Tests
- Production Deployment

Jede Phase soll ein möglichst funktionsfähiges Zwischenergebnis liefern.

## 26. Codequalität

Ich erwarte:

- Sauberen und verständlichen Code
- Sinnvolle Namenskonventionen
- Modularität
- Wiederverwendbare Komponenten
- Type Safety
- Fehlerbehandlung
- Logging
- Dokumentation
- Automatisierte Tests
- Wartbare Architektur
- Möglichst wenige unnötige Abhängigkeiten

Vermeide:

- Hardcodierte Medienquellen im Frontend
- Hardcodierte Zugangsdaten
- Unnötig komplexe Architektur
- Nicht funktionierende Platzhalter
- Fake-APIs
- Erfundenen Medienfortschritt
- Erfundenen Provider-Support
- Funktionen, die nur visuell existieren, aber nicht funktionieren

Mock-Daten dürfen während der Entwicklung verwendet werden, müssen jedoch eindeutig als solche gekennzeichnet sein.

## 27. Dokumentation und Deployment

Erstelle eine vollständige README mit:

- Projektbeschreibung
- Voraussetzungen
- Installation
- Docker-Setup
- Environment Variables
- Datenbankmigrationen
- Erstellung des ersten Admin-Accounts
- Starten und Stoppen
- Development-Modus
- Production-Modus
- Reverse-Proxy-Konfiguration
- Backup und Restore
- Fehlerbehebung
- Hinzufügen neuer Provider
- API-Dokumentation
- Browser-Erweiterungsinstallation

Das Projekt soll nach der initialen Konfiguration möglichst einfach über folgenden Befehl gestartet werden können:

```bash
docker compose up --build -d
```

## 28. Arbeitsweise

Arbeite iterativ und nicht unüberlegt.

Bevor du mit der Implementierung beginnst:

1. Analysiere alle Anforderungen.
2. Identifiziere Widersprüche und unklare Punkte.
3. Stelle mir gezielte Rückfragen.
4. Frage insbesondere nach den gewünschten externen Webseiten und Diensten.
5. Prüfe deren Integrationsmöglichkeiten.
6. Schlage eine geeignete Architektur vor.
7. Erstelle einen realistischen Entwicklungsplan.
8. Warte auf meine Bestätigung wichtiger Entscheidungen.

Wenn du Zugriff auf ein bestehendes Repository hast, untersuche zunächst dessen Inhalt, bevor du Dateien erstellst oder veränderst.

Wenn du Zugriff auf ein Terminal hast, führe Builds, Tests und notwendige Überprüfungen selbst aus.

Behaupte niemals, dass ein Feature funktioniert, wenn es nicht implementiert oder überprüft wurde.

Wenn eine Integration nicht möglich ist, erkläre die Ursache und schlage eine praktikable Alternative vor.

Halte mich während der Entwicklung über wichtige Entscheidungen, Probleme und Fortschritte auf dem Laufenden.

## 29. Deine erste Antwort

Beginne noch nicht mit dem Schreiben des vollständigen Codes.

Stelle mir zuerst strukturierte Fragen zu folgenden Themen:

- Welche Anime-Webseiten möchte ich integrieren?
- Welche Film- und Serien-Webseiten möchte ich integrieren?
- Welche Manga-, Manhwa- und Manhua-Webseiten möchte ich integrieren?
- Welche Novel-Webseiten möchte ich integrieren?
- Welche Inhalte müssen zwingend innerhalb meiner Webseite konsumierbar sein?
- Bei welchen Inhalten sind externe Weiterleitungen akzeptabel?
- Welche Funktionen sind für die erste Version unverzichtbar?
- Welche Designrichtung bevorzuge ich?
- Welche Metadaten-Dienste möchte ich verwenden?
- Möchte ich bestehende Dienste wie Jellyfin integrieren?
- Soll die Browser-Erweiterung direkt entwickelt werden oder erst später?
- Welche Anforderungen habe ich an Accounts und Sicherheit?
- Wie soll die Plattform deployed werden?

Stelle bei Bedarf weitere Fragen.

Frage nicht erneut nach Anforderungen, die in diesem Prompt bereits eindeutig beantwortet wurden.

Erstelle nach meinen Antworten einen konkreten Architektur- und Implementierungsplan.

Das langfristige Ziel ist eine vollständig funktionsfähige, persönliche, selbst gehostete Medienplattform, über die ich möglichst sämtliche Medien zentral entdecken, verwalten, lesen, schauen und geräteübergreifend fortsetzen kann, ohne alle Inhalte selbst hosten zu müssen.