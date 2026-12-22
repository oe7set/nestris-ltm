# ruff: noqa: E501, RUF001  (descriptions read better unwrapped)
"""Registry of every page, view and endpoint NestrisLTM offers.

The admin UI's overview page renders this list, so a new page only has to
be registered here to show up there (with its URL, purpose and status).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

Group = Literal["admin", "display", "overlay", "diagnostics", "api", "tray"]
Status = Literal["available", "planned"]


@dataclass(frozen=True, slots=True)
class PageInfo:
    id: str
    group: Group
    path: str  # URL path, or a tray menu label for group "tray"
    title_de: str
    title_en: str
    description_de: str
    description_en: str
    public: bool = False  # reachable without login (OBS, kiosk screens)
    status: Status = "available"
    phase: int | None = None  # roadmap phase for planned entries

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


PAGES: tuple[PageInfo, ...] = (
    # ------------------------------------------------------------ admin UI
    PageInfo("dashboard", "admin", "/#/", "Dashboard", "Dashboard",
             "Live-Status: Datenbank, Broker, Stationen, laufende Spiele, Log.",
             "Live status: database, broker, stations, running games, log."),
    PageInfo("players", "admin", "/#/players", "Spieler", "Players",
             "Spieler suchen, anlegen, bearbeiten, zusammenführen, Karten verwalten, pro Event ausblenden; mehrere auf einmal löschen/wiederherstellen; auch am Handy.",
             "Search, create, edit and merge players, manage cards, hide per event; delete/restore several at once; works on phones."),
    PageInfo("games", "admin", "/#/games", "Spiele", "Games",
             "Alle Spiele mit Filtern (Event, Station, nicht zugeordnet, Cheat, ungültig), bearbeiten, anlegen, ausblenden; Mehrfachauswahl zum Löschen, Aus-/Einblenden und Zuweisen; auch am Handy.",
             "All games with filters (event, station, unassigned, cheat, invalid); edit, create, hide; multi-select to delete, hide/show and assign; works on phones."),
    PageInfo("events", "admin", "/#/events", "Events", "Events",
             "Events mit Zeitfenster anlegen und aktivieren; nur Spiele im Fenster des aktiven Events zählen.",
             "Create events; the event running now is active, only games inside its window count."),
    PageInfo("results", "admin", "/#/results", "Ergebnisse", "Results",
             "Siegertreppchen und Highscore des aktiven Events zum Drucken; CSV-Export von Highscore, Spielen und Spielern (optional mit Kontaktdaten, protokolliert).",
             "Podium and highscore of the active event, printable; CSV export of highscore, games and players (contact data optional, logged)."),
    PageInfo("stations", "admin", "/#/stations", "Stationen & Geräte", "Stations & devices",
             "Capture-Stationen mit Live-Zustand (umbenennen, pro Event ausblenden, entfernen); Tab Leistung: Erkennung, Kamera, Live-Verbindung und Rechnerwerte jeder Station (CPU-Takt mit Drossel-Warnung, Temperatur, Leistungsaufnahme falls messbar, RAM, Wartezeit, Platz für Aufnahmen); Tab Versionen & Updates: Stationen, Terminals und Kartenleser mit Version, Stationen und Leser per Klick aktualisieren.",
             "Capture stations with live state (rename, hide per event, remove); tab performance: recognition, camera, live link and computer readings of every station (CPU clock with throttling warning, temperature, power where measurable, memory, waiting time, space for recordings); tab versions & updates: stations, terminals and card readers with their versions, update stations and readers with one click."),
    PageInfo("audit", "admin", "/#/audit", "Protokoll", "Audit log",
             "Wer hat wann was geändert (vorher/nachher); Filter nach Objekt, Aktion, Person, Zeitraum und Freitext, CSV-Export.",
             "Who changed what and when (before/after); filter by object, action, person, time and free text, CSV export."),
    PageInfo("settings", "admin", "/#/settings", "Einstellungen", "Settings",
             "Tabs: Allgemein (Sprache), Turnier & Szenen (neue Runde automatisch, Herzen-Standards), Highscore-Anzeige (Schriftgröße, Autoscroll, Effekte, Meldungen, Transparenz, Celebration, Scroll, Adressen), Zugang (Admins, API-Tokens).",
             "Tabs: general (language), tournament & scenes (automatic next round, hearts defaults), highscore display (font size, autoscroll, effects, banners, transparency, celebration, scroll, addresses), access (admins, API tokens)."),
    PageInfo("updates", "admin", "/#/updates", "Updates", "Updates",
             "Nach neuen Versionen suchen (GitHub), Versionshinweise lesen, per Klick installieren (mit Datenbank-Sicherung), ältere Version wählen.",
             "Look for new versions (GitHub), read release notes, install with one click (with a database backup), pick an older version."),
    PageInfo("database", "admin", "/#/database", "Datenbank", "Database",
             "Zustand der Datenbank mit Erklärung und Lösungsschritten (erscheint von selbst, wenn sie nicht nutzbar ist); Verbindung testen und ändern, Backups erstellen und wiederherstellen (am Host-PC).",
             "Database state with explanation and solution steps (shown by itself when it is not usable); test and change the connection, create and restore backups (on the host PC)."),
    PageInfo("spool", "admin", "/#/spool", "Fehlgeschlagene Ergebnisse", "Failed results",
             "Ergebnisse, die nicht gespeichert werden konnten: Grund und Inhalt ansehen, erneut versuchen oder verwerfen.",
             "Results that could not be stored: see reason and content, retry or discard."),
    PageInfo("pages", "admin", "/#/pages", "Übersicht", "Overview",
             "Diese Seite: alle Seiten, Anzeigen, Overlays und Schnittstellen.",
             "This page: every page, display, overlay and interface."),
    PageInfo("tournament", "admin", "/#/tournament", "Turnier", "Tournament",
             "Phase (Quali / fixiert) mit FIX/UNSEED; Tab Turnierbaum: Größe, Sieger per Klick, Spieler aus dem Baum nehmen, Spielerliste und Hilfe ausblendbar, Zoom/Einpassen, Fokus und Vollbild; Tab Matches & Herzen: Herzen pro Match, Verlauf mit Rückgängig.",
             "Phase (qualifying / fixed) with FIX/UNSEED; tab bracket: size, click winners, remove players, player list and help can be hidden, zoom/fit, focus and full screen; tab matches & hearts: hearts per match, history with undo."),
    PageInfo("regie", "admin", "/#/regie", "Regie", "Control room",
             "Der Turnierbetrieb nach Stationen: Phase mit FIX, wer wo gegen wen spielt, Live-Score, Herzen −/+, neue Runde und welche Matches noch fehlen.",
             "The event by station: phase with FIX, who plays where against whom, live score, hearts −/+, next round and which matches are left."),
    PageInfo("studio", "admin", "/#/studio", "Szenen-Studio", "Scene studio",
             "Alle Szenen mit Vorschau und OBS-Adresse; neue Szene aus einer Vorlage (4 Spieler, 1 gegen 1, ein Spieler mit oder ohne Gegner); Einzelanzeigen für alle Spieler auf einmal; Editor wie OBS: Bühne 1920×1080 mit Zoom, Ebenen, Eigenschaften in Pixeln, Aussehen, Stationen & Ablauf; Standard-Layouts anpassen.",
             "Every scene with a preview and its OBS address; new scene from a template (4 players, 1 vs 1, one player with or without opponent); player views for everyone at once; editor like OBS: 1920×1080 stage with zoom, layers, properties in pixels, look, stations & flow; adapt standard layouts."),
    PageInfo("studio-layout", "admin", "/#/studio/layout/new", "Layout ohne Szene", "Layout without a scene",
             "Ein Layout ohne Szene bauen, aus Vorlage oder leer (gleicher Editor wie bei Szenen).",
             "Build a layout without a scene, from a template or blank (same editor as for scenes)."),
    PageInfo("studio-screens", "admin", "/#/studio/screens", "Start / Pause / Ende", "Start / break / end",
             "Die drei Bilder für OBS bearbeiten: Text, Countdown starten, Top-Highscores, nächstes Match, Logos und Sponsoren.",
             "Edit the three screens for OBS: text, start the countdown, top highscores, next match, logos and sponsors."),
    PageInfo("obs-dock", "admin", "/#/obs-dock", "OBS-Bedienfeld", "OBS dock",
             "Das Dock „NestrisLTM“ in OBS (öffnet das OBS-Plugin selbst): Herzen, OBS-Szene umschalten, Quellen hinzufügen, OBS einrichten.",
             "The dock “NestrisLTM” in OBS (opened by the OBS plugin itself): hearts, switch the OBS scene, add sources, set OBS up."),
    # ------------------------------------------------------------ public displays
    PageInfo("kiosk", "display", "/view/highscore", "Highscore + Turnierbaum", "Highscore + bracket",
             "Vollbild-Anzeige mit allen Animationen (Flug-Animationen, Score-Train, Meldungen, Sieger-Feier). Auch für OBS geeignet.",
             "Full-screen display with all animations (flights, score train, banners, champion celebration). Works in OBS too.",
             public=True),
    PageInfo("kiosk-highscore", "display", "/view/highscore?only=highscore", "Nur Highscore", "Highscore only",
             "Nur die Highscore-Spalte, volle Breite.", "Only the highscore column, full width.", public=True),
    PageInfo("kiosk-bracket", "display", "/view/highscore?only=bracket", "Nur Turnierbaum", "Bracket only",
             "Nur der Turnierbaum, volle Breite. Mit &transparent=1 ohne Hintergrund für OBS.",
             "Only the bracket, full width. Add &transparent=1 for a transparent OBS background.", public=True),
    PageInfo("kiosk-portrait", "display", "/view/highscore?layout=portrait", "Highscore + Turnierbaum (Hochformat)",
             "Highscore + bracket (portrait)",
             "Für hochkant gedrehte Bildschirme (9:16, z. B. 1080×1920): Highscore oben, Turnierbaum unten, automatisch eingepasst.",
             "For screens turned upright (9:16, e.g. 1080×1920): highscore on top, bracket below, fitted automatically.",
             public=True),
    PageInfo("tournament-console", "display", "/view/tournament-admin", "Turnierkonsole (Vollbild)", "Tournament console (full screen)",
             "Die Turniersteuerung als eigene Seite, z. B. auf einem Tablet.",
             "The tournament control as a page of its own, e.g. on a tablet."),
    # ------------------------------------------------------------ OBS overlays
    PageInfo("overlay-scene", "overlay", "/o/<szene>", "Overlay je Szene", "Overlay per scene",
             "Feste OBS-Browserquelle (1920×1080, transparent) je Szene. Layouts: Einzel, Einzel kompakt, 1 gegen 1, 2 × 1 gegen 1, 4 Spieler. Optionen: ?bg=dark, ?lang=en.",
             "Fixed OBS browser source (1920×1080, transparent) per scene. Layouts: single, single compact, 1 vs 1, 2 × 1 vs 1, 4 players. Options: ?bg=dark, ?lang=en.",
             public=True),
    PageInfo("overlay-screen", "overlay", "/screen/<start|break|end>", "Start, Pause, Ende", "Start, break, end",
             "Vollbild für OBS (1920×1080) mit Text, Countdown, Highscore, nächstem Match und Logos; bearbeiten im Szenen-Studio.",
             "Full picture for OBS (1920×1080) with text, countdown, highscore, next match and logos; edited in the scene studio.",
             public=True),
    PageInfo("overlay-round", "api", "/api/scenes/<szene>/rounds", "Neue Runde (Stream Deck)", "New round (Stream Deck)",
             "POST mit API-Token (Recht „scenes“) startet die nächste Runde einer Szene, z. B. per Stream-Deck-Taste.",
             "POST with an API token (scope “scenes”) starts the next round of a scene, e.g. from a Stream Deck button."),
    PageInfo("api-recording", "api", "/api/games/<id>/recording", "Aufzeichnung (NGF)", "Recording (NGF)",
             "Ein Spiel als NestrisChamps-NGF (gzip), z. B. für NestrisChamps oder den Replay-Viewer von nestris-core. ?download=true speichert die Datei.",
             "A game as NestrisChamps NGF (gzip), e.g. for NestrisChamps or nestris-core's replay viewer. ?download=true saves the file.",
             public=True),
    PageInfo("api-station-upload", "api", "/api/stations/<station>/games/<game_id>/ngf", "Aufnahme-Upload der Stationen", "Station recording upload",
             "PUT von nestris-station nach jedem Spiel (API-Token mit Recht „stations“).",
             "PUT from nestris-station after every game (API token with the “stations” scope)."),
    PageInfo("ws-scene", "api", "/ws/scene/<szene>", "WebSocket Szene", "WebSocket scene",
             "Zustand einer Szene plus Live-Frames (60 Hz) der Slots.",
             "A scene's state plus the slots' live frames (60 Hz).", public=True),
    # ------------------------------------------------------------ diagnostics
    PageInfo("status", "diagnostics", "/status", "Statusseite", "Status page",
             "Einfache Statusseite für Diagnosen, auch ohne gebaute Admin-Oberfläche.",
             "Plain status page for troubleshooting, works without the admin UI build."),
    PageInfo("health", "diagnostics", "/api/health", "Health", "Health",
             "Läuft der Server, ist die Datenbank verbunden (JSON).",
             "Is the server up, is the database connected (JSON)."),
    PageInfo("diagnostics", "diagnostics", "/api/diagnostics", "Diagnose (JSON)", "Diagnostics (JSON)",
             "Broker, Datenbank, Zähler, Warteschlange und alle Stationen als JSON.",
             "Broker, database, counters, spool and all stations as JSON."),
    PageInfo("attention", "diagnostics", "/api/attention", "Braucht Aufmerksamkeit (JSON)", "Needs attention (JSON)",
             "Offene Punkte für die Glocke: Broker, Stationen offline, fehlgeschlagene Ergebnisse, Spiele ohne Spieler, Cheat-Verdacht, kein Event, neue Spieler, Update.",
             "Open items for the bell: broker, stations offline, failed results, games without a player, suspected cheats, no event, new players, update."),
    PageInfo("db-status", "diagnostics", "/api/db/status", "Datenbank-Diagnose (JSON)", "Database diagnosis (JSON)",
             "Zustand, Fehler, Versuche, Schema-Version und Verbindung (ohne Passwort); am Host-PC auch ohne Login.",
             "State, error, attempts, schema version and connection (without password); on the host PC without login."),
    PageInfo("logs", "diagnostics", "/api/diagnostics/logs", "Log (JSON)", "Log (JSON)",
             "Letzte Log-Einträge; ?after_id=&level= zum Filtern.",
             "Recent log records; filter with ?after_id=&level=."),
    # ------------------------------------------------------------ interfaces
    PageInfo("ws-kiosk", "api", "/ws/kiosk", "WebSocket Highscore/Turnier", "WebSocket highscore/tournament",
             "Highscore, Statistik, Score-Train, Turnierbaum und Anzeige-Einstellungen live (TournamentHigscore-Protokoll).",
             "Highscore, stats, score train, bracket and display settings live (TournamentHigscore protocol).",
             public=True),
    PageInfo("ws-live", "api", "/ws/live", "WebSocket Live-Feed", "WebSocket live feed",
             "Snapshot aller Stationen, danach station-, live- und game_event-Nachrichten.",
             "Snapshot of all stations, then station, live and game_event messages.",
             public=True),
    PageInfo("ws-obs", "api", "/ws/obs", "WebSocket OBS-Plugin", "WebSocket OBS plugin",
             "Verbindung des OBS-Plugins obs-nestrisltm, nur auf diesem PC (Token in obs-bridge.json).",
             "Connection of the OBS plugin obs-nestrisltm, this PC only (token in obs-bridge.json)."),
    PageInfo("api-docs", "api", "/docs", "API-Dokumentation", "API documentation",
             "Alle REST-Schnittstellen interaktiv (OpenAPI).",
             "Every REST endpoint, interactive (OpenAPI)."),
    PageInfo("api-terminal", "api", "/api/terminal/v1", "Terminal-API", "Terminal API",
             "Schnittstelle des Spieler-Terminals (nestris-terminal): Karte prüfen, anmelden, Spielerseite, Score eintragen, Highscore. API-Token mit Recht „terminal“.",
             "Interface of the player terminal (nestris-terminal): card lookup, registration, player page, self-reported scores, highscore. API token with the “terminal” scope."),
    # ------------------------------------------------------------ tray menu
    PageInfo("tray-open", "tray", "Öffnen", "Öffnen", "Open",
             "Holt das Fenster nach vorne (auch: Doppelklick aufs Tray-Symbol).",
             "Brings the window to the front (also: double-click the tray icon)."),
    PageInfo("tray-database", "tray", "Datenbankproblem anzeigen …", "Datenbankproblem anzeigen …", "Show database problem …",
             "Nur sichtbar, wenn die Datenbank nicht nutzbar ist: öffnet das Fenster mit Erklärung und Lösung.",
             "Only shown while the database is not usable: opens the window with explanation and fix."),
    PageInfo("tray-browser", "tray", "Im Browser öffnen", "Im Browser öffnen", "Open in browser",
             "Öffnet die Oberfläche im Standard-Browser.", "Opens the UI in the default browser."),
    PageInfo("tray-diagnostics", "tray", "Diagnose (JSON)", "Diagnose (JSON)", "Diagnostics (JSON)",
             "Öffnet die Diagnose-Daten im Browser.", "Opens the diagnostics data in the browser."),
    PageInfo("tray-logs", "tray", "Log-Ordner öffnen", "Log-Ordner öffnen", "Open log folder",
             "Öffnet den Ordner mit den Logdateien.", "Opens the folder with the log files."),
    PageInfo("tray-autostart", "tray", "Mit Windows starten", "Mit Windows starten", "Start with Windows",
             "Startet NestrisLTM bei der Windows-Anmeldung minimiert im Tray.",
             "Starts NestrisLTM minimized to the tray when you sign in to Windows."),
    PageInfo("tray-quit", "tray", "Beenden", "Beenden", "Quit",
             "Beendet NestrisLTM sauber (Fenster schließen lässt es weiterlaufen).",
             "Quits NestrisLTM cleanly (closing the window keeps it running)."),
)  # fmt: skip
