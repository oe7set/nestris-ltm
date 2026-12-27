# Operations guide: NestrisLTM

How to install, run, back up and troubleshoot NestrisLTM on the host PC of
the tournament. Design: [ARCHITECTURE.md](ARCHITECTURE.md).

## Overview

```
stations (nestris-station) ──MQTT 1883──► Mosquitto ──► NestrisLTM ──► PostgreSQL
            └──HTTP 7990 (recording upload)──────────────────┘
OBS / kiosk screens / player terminal ──HTTP 7990──► NestrisLTM
```

Everything runs on the host PC: **PostgreSQL** and **Mosquitto** as Windows
services, **NestrisLTM** as a tray app of the signed-in user.

## Install

Run `NestrisLTM-Setup-<version>.exe` (needs admin rights) as the user that
will run the tournament.

| Wizard page | What happens |
|---|---|
| Components | *PostgreSQL 18* and *Mosquitto*: installed if missing (downloaded from the official sources, SHA-256 checked), otherwise the existing installation is used. Untick them to use servers elsewhere. |
| Tasks | Autostart in the tray at sign-in; firewall rules for TCP 7990 (NestrisLTM) and 1883 (MQTT), limited to the local subnet. |
| Database | New PostgreSQL: choose the password of the user `postgres` (**write it down**). Existing PostgreSQL: its port is detected; enter the password of its user (empty keeps the current NestrisLTM setting). |
| Check | After the installation the result of `nestris-ltm check` (database, broker, port) is shown. |

The installer also

- sets the PostgreSQL and Mosquitto services to **start automatically**,
- writes [packaging/mosquitto/mosquitto.conf](../packaging/mosquitto/mosquitto.conf)
  to `C:\Program Files\mosquitto\mosquitto.conf` (an existing different file
  is kept as `mosquitto.conf.before-nestrisltm`) and restarts the broker:
  `persistence true` keeps queued results across broker restarts, and
  anonymous access is allowed (fine on a closed tournament LAN, see
  [Security](#security)),
- writes the database connection to `%APPDATA%\NestrisLTM\config.toml`.

The NestrisLTM database (`nestrisltm`) and its tables are created by the app
on its first start. An update is the same setup run again; data and settings
stay.

### First start

1. NestrisLTM opens its window: create the **first admin account** (only
   possible on the host PC itself).
2. *Einstellungen → API-Tokens*: create tokens for the stations (scope
   `stations`) and the player terminal (scope `terminal`).
3. *Events*: create the event and activate it.
4. Stations: in each `station.toml` set the `[mqtt] host` to the host PC's IP
   and the `[host]` URL `http://<host-ip>:7990` plus the token file; set
   `live_max_hz = 60`. The dashboard shows them as soon as they connect.

## Running

- **Closing the window keeps NestrisLTM running in the tray.** *Beenden* in
  the tray menu stops it (buffered live frames are written first).
- Tray icon: green = database and broker OK, orange = one missing, red =
  core not running. The tooltip has details; *Diagnose* in the admin UI shows
  stations, MQTT rate, errors and the live log.
- The admin UI and all displays are at `http://<host-ip>:7990/` (overview of
  all pages: `/#/pages`). OBS browser sources use `/o/<scene>`.
- **Portrait screen** (a TV turned upright, 9:16): turn it in Windows
  (*Einstellungen → System → Bildschirm → Bildschirmausrichtung: Hochformat*)
  and open `http://<host-ip>:7990/view/highscore?layout=portrait` full screen,
  e.g. `chrome --kiosk --app=<url>`. Highscore on top, the bracket below; the
  bracket zooms itself so the whole tree is always visible.
- Station results are written to a durable spool first. If the database is
  down, nothing is lost: results are stored when it is back. Results sent
  while NestrisLTM itself is down are queued by Mosquitto (persistent session).

## The event day: qualifying → FIX → rounds

The admin UI is grouped by task: **Betrieb** (Dashboard, *Regie*, *Turnier*),
**Daten** (Spieler, Spiele, Events), **Gestaltung** (*Szenen-Studio*) and
**System** (*Stationen & Geräte*, Protokoll, Updates, *Einstellungen*,
Übersicht). Old addresses (`#/scenes`, `#/matches`, `#/devices`) lead to
their new place. *Menü einklappen* (Ctrl+B) folds the menu to its icons, the
names appear under the mouse; every browser remembers it.

**Needs attention.** The bell next to *NestrisLTM* (and the first card on
the dashboard) lists what needs a look, each entry a link to where it is
fixed: MQTT broker down, stations that were active in the last hours and are
offline now, results that could not be stored (*System → Fehlgeschlagene
Ergebnisse*: reason and content, *Erneut versuchen* puts one back into the
queue, *Verwerfen* deletes it), games without a player, games with a suspected
cheat or failed validation, no active event, automatically created players to
check, an available update. A new or growing problem also shows a toast;
*Ton bei neuen Problemen* in the bell adds a beep (per browser). FIX lists the
open games and players in its confirmation. The tray shows a balloon when the
broker goes away or a station drops out.

*Spiele* and *Spieler* work on a phone too: the menu folds into a button
at the top, the lists turn into cards, and the game filters fold behind
*Filter*. Both lists have a checkbox per row (the head box selects the whole
page; the selection survives paging and is cleared when the filters change)
and an action bar: games can be hidden or shown in the active event,
assigned to a player, unassigned or deleted (with a confirmation; frames and
recording go too, and a replay scene playing one of them stops), at most 500
at once and all or nothing. Players can be deleted (soft, their games stay)
or restored; a restore whose nickname is taken meanwhile is skipped and
named. Every changed game or player gets its own audit entry.

1. **Qualifying.** With an active event and the bracket not fixed, the
   bracket fills live from the highscore. Every scene with flow
   *Automatisch (Turnierphase)* shows the current game of each station (the
   overlay says QUALI); a new game replaces the finished one at once.
2. **FIX.** The banner on *Regie*, *Turnier* and the dashboard shows the
   phase; *FIX: Turnier starten* freezes the seeding. The scenes switch to
   rounds by themselves and start round 1 fresh.
3. **Rounds with hearts.** One game per slot and round. *Regie* shows
   per station who plays against whom, with hearts − / + and *Neue Runde*,
   and which matches are left. *Turnier* → *Matches & Herzen* lists
   every match with its history and *Rückgängig*.
4. **UNSEED** (banner) undoes the fix: winners and hearts are lost, the
   scenes show qualifying again.

Per scene the flow can be overridden in the studio (*Stationen & Ablauf*):
*Immer Quali* (e.g. a
qualifying screen next to the stage) or *Immer Runden*. Whether the next
round starts by itself (everyone finished, someone starts again) is one
global switch: *Einstellungen* → *Turnier & Szenen* → *Neue Runde*
per Knopf / automatisch.

**Regie** goes by station; showing and switching scenes is OBS's job.
One card per station: who plays (large), station state, live score, level and
lines, the opponent with their station, hearts − / +. Opponents stand side by
side with *Neue Runde* between them: it moves on every scene that shows these
two stations against each other (the tooltip names them). Without such a scene
the button is off and says why. The menu *⋯* of a card has *Slot
zurücksetzen* (play again in this round), *Spiel öffnen* and *Spieler …*
(assign or change the player of the game). Beside the stations *Noch zu
spielen* lists the matches that are left, running ones first: *läuft*,
*bereit* (both players at a station), *Spieler fehlt*, *offen* and *wartet*
(with the match whose winner comes in). *Auf Stationen legen* puts a match on
two stations by hand, only needed without the players' cards; *Handzuordnung
aufheben* in the card's menu goes back. In qualifying there are only the
stations.

**No card on a station:** *Spieler eintragen* puts a player there by hand:
pick one, or type a new name and choose *Neuen Spieler … anlegen*. Overlays
and the Stream Deck show the name at once, and games count for that player as
with a card, also the one that is running. The entry (*von Hand*) stays, also
over a restart, until a card with a name is put on the reader, *✕* removes it
or the player is entered at another station. A player whose card is on another
station cannot be entered (the message says where).

**Names in the overlay** follow the station: a new card shows its name at
once, also beside the finished game of the player before (whose hearts and
result are then hidden). Taking the card away keeps the last name until the
next round. A fixed name in the studio (*Stationen & Ablauf*) always wins.

Taking or giving a heart (Regie or *Matches & Herzen*) offers *Rückgängig* in
its message for a few seconds. The games list offers games that arrived
meanwhile (*N neue Spiele – anzeigen*) instead of jumping; a running game's
page and the stations tab update by themselves.

**Room for the bracket** (*Turnier* → *Turnierbaum*). The explanation sits
behind *? Hilfe*; the console fills the window down to its bottom edge.
*Fokus* hides the page header, the tabs and the admin menu and leaves one
slim line with the phase and FIX (*Fokus beenden* or Esc goes back; reset
winners and UNSEED are on the normal view). *Vollbild* shows only the
console. Inside the console: *☰ PLAYERS* folds the player list away, *FIT*
zooms the whole tree into view (and keeps it fitted as the bracket changes),
− / + or Ctrl + mouse wheel zoom by hand, *1:1* resets, *?* shows the
console's own help. Once the bracket is fixed, the locked size controls are
hidden. Every browser remembers these choices. The console in its own window
(*Konsole im eigenen Fenster*) keeps its FIX / RESET / UNSEED buttons.

## Hearts in the 1 vs 1 (*Turnier* → *Matches & Herzen*)

Once the bracket is fixed (*Turnier* → FIX), every match between two players
is played for hearts: both start with 2 (*Einstellungen* → *Turnier &
Szenen* → *Herzen pro Spieler*, also before FIX; per match e.g. 3 for the
final under *Turnier* → *Matches & Herzen*). The loser of a round loses a heart;
a tie costs nobody one. At 0 hearts the opponent is set as the winner in the
bracket (kiosk, console and overlays update); giving the heart back removes
that winner again. FIX, reset and unseed start all hearts over.

- *Regie*: − / + at each station; *Turnier* → *Matches & Herzen*:
  − / + per player, hearts per match, history with *Rückgängig*.
- *Verlierer automatisch erkennen* (off by default): when both players of a
  pair finished their game, the lower score loses a heart at once (tie:
  nobody); undo it in the history. Every pair of a scene plays its own
  rounds (`2x1v1`: top and bottom match separately, `POST /api/scenes/<scene>/rounds?group=0|1`).
- Overlays (`1v1`, `2x1v1`) show the hearts of the match bound to each pair
  of the scene. The match is found by itself (the cards on the two stations
  belong to the two players of an open match; scenes in qualifying are never
  bound) or put there by hand on *Regie* (a manual choice always wins).
- The same two games cost one heart, however many scenes show them.

### Stream Deck

Create an API token with the scope `control` (*Einstellungen* → API-Tokens).
Every request sends it as the header `Authorization: Bearer <token>`. The
URLs name the scene and the slot (slot 0 = left player of the first pair):

| Request | Effect |
|---|---|
| `POST /api/control/scenes/<scene>/slots/<slot>/lives/lose` | take a heart |
| `POST …/lives/gain` | give one back |
| `POST …/lives/set/<n>` | set to n (idempotent) |
| `POST …/lives/cycle` | 2 → 1 → 0 → 2 |
| `POST …/lives/undo` | undo the last change of that match |
| `GET  …/lives` | `{"player", "lives", "max", "winner_id", …}` |
| `POST /api/control/scenes/<scene>/slots/<slot>/reset` | let the slot play again in this round |
| `PUT  /api/control/next-round` | `{"next_round": "manual" \| "auto"}` for all scenes |
| `POST /api/control/stations/<station>/lives/cycle` or `…/undo` | hearts of the player whose card is on the station, whatever the scenes show (`409` with `no_player` / `no_match`) |
| `GET  /api/control/state` | stations (player, hearts) and scenes (slots, rounds) in one answer |

**Recommended: the plugin *NestrisLTM*** (`../nestris-streamdeck`). Address
and token are entered once for all keys, stations and scenes are picked from a
list. Keys: *Herzen* (one per station: name and pixel hearts of the player
whose card is on it, short press 2 → 1 → 0 → 2, long press undoes the last
change of the match; without a card the station's name), *OBS* keys that
switch the OBS scene and show the names of one, two or four stations (they
need the WebSocket server of OBS: *Werkzeuge → WebSocket-Servereinstellungen*,
same PC), *Nächste Runde*
(asks again while a game runs), *Slot zurücksetzen* (always asks again) and
*Runden-Automatik*. It needs `GET /api/control/state`; an older NestrisLTM
shows as `LTM zu alt`. The action *NestrisLTM Herzen* of the older
*MultiStageButton* plugin keeps working.

Alternatively the *Multi Stage Button* / *3 Stage Button* of the same plugin
(the 2/3/4-stage variants work since version 0.2): three stages titled
`♥♥`, `♥`, `–`, each with an HTTP action (`POST`, the header above): stage
1 → `…/lives/set/2`, stage 2 → `…/lives/set/1`, stage 3 → `…/lives/set/0`.
Each stage sets a fixed value, so the count is never wrong; the key's
picture can differ when hearts were changed elsewhere.

Next round from the Stream Deck: `POST /api/control/scenes/<scene>/rounds`
(`?group=0|1` for one pair of a `2x1v1` scene). `409` = no match bound to
that pair yet.

### Camera layouts (16:9)

`1v1_cam` and `2x1v1_cam` keep transparent areas for the player cameras:
camera | stats | board ‖ board | stats | camera, name and hearts above each
camera; `2x1v1_cam` gives every player a quadrant (top pair, bottom pair).
In OBS put the camera sources *below* the browser source, positioned in
those areas (*Szenen* → *Rahmen für Kamerabereiche zeigen* draws frames around them).

### NES style

NES is the standard style of every scene (*Szenen-Studio* → scene → *Aussehen*;
`?style=nes|modern` in the URL overrides it). It gives every layout the NES look: pixel font, black boxes with the NES frame,
numbers like `181,290`, the game's HUD words (LINES, LV, NEXT, TRT, DRT),
green lead / red deficit. Best with `1v1_cam` and `2x1v1_cam`. The font is
"Press Start 2P" (bundled, SIL Open Font License). If the font
"NES Tetris" is installed on the PC that runs OBS, the overlay uses it
instead; it is not shipped with NestrisLTM because its licence allows
non-commercial use only.

### OBS plugin

The plugin `obs-nestrisltm` (own repository, Windows x64, OBS 31.1 or newer)
connects OBS with NestrisLTM **on the same PC**. The setup installs it when
OBS is found (task *OBS-Plugin*) into
`C:\ProgramData\obs-studio\plugins\obs-nestrisltm`; restart OBS afterwards.

- **Source**: *Quellen → + → NestrisLTM*, then choose under *Inhalt*: your
  scenes, highscore, bracket (also transparent, to lay over something) or
  *Start/Pause/Ende*. It can be changed at any time. If OBS starts before
  NestrisLTM, the picture appears as soon as NestrisLTM runs.
- **Dock** *NestrisLTM* (shown on the first start; later *Docks* menu): hearts
  − / + of the match on air with *Rückgängig* and the match of each pair, OBS
  scenes with one click (in studio mode: into the preview), rounds, *Quelle
  hinzufügen*.
- **OBS einrichten** (in the dock): one finished OBS scene per entry. It only
  adds: a content that is in some OBS scene already is skipped, also when
  that scene was renamed, so it can be run again after adding a scene in the
  studio.
- **Start / Pause / Ende** (*Szenen-Studio* → *Start / Pause / Ende*): texts,
  countdown, top highscores, next match (the first open match that is on no
  stage yet) and logos (PNG, JPG, WebP up to 5 MB, shown in turn). The
  countdown survives reloads and restarts.

The plugin finds NestrisLTM through `%APPDATA%\NestrisLTM\obs-bridge.json`
(port and a token that changes on every start). Dock messages: *läuft nicht*
= start NestrisLTM; *passen nicht zusammen* = run the newest setup, restart
OBS; *abgelehnt* = a second OBS is open, or NestrisLTM is older than 0.12.
With a custom `data_dir` set the environment variable
`NESTRIS_LTM_OBS_BRIDGE` to the full path of that file for OBS.

### Scene studio

*Szenen-Studio* (`/#/studio`) holds everything about scenes: how they look,
which stations they show, their flow. *Regie* only knows stations. Every scene is a browser source for
OBS on a **fixed 1920 × 1080 stage** (set the browser source to 1920 × 1080;
it scales to any size).

- **Overview**: every scene with a live preview image (demo data, so it is
  never empty), its OBS address (*URL kopieren*) and whether it uses a fixed
  standard layout (*Standard*) or its own one (*Angepasst*).
  Scenes with players against each other form a block with their player
  views. *+ Neue Szene* asks three things: what to show (4 players, 1 vs 1,
  one player with opponent, one player alone), which **template** (the most
  used ones first, ★) and who plays. The scene gets its own copy of the template, so every
  element can be moved at once. The fixed built-in layouts are still there
  (*Feste Standard-Layouts*). *Mehr* holds import, export and *Neues
  Layout* (a layout without a scene).
- **1 vs 1 templates**: *Arena*, *WM klassisch*, *WM mit Kameras außen*, *WM
  ohne Kameras*, *Kamera groß*, *Bauchbinde* and *Bauchbinde mit
  Spielfeldern*, besides the standard ones.
- **Player views** (*Einzelanzeigen*): one player of a main scene full screen,
  with the opponent's name, station, score, gap, hearts and a small board.
  *Einzelanzeigen für alle Spieler anlegen* at a main scene creates one scene
  per player in one go, e.g. four for *2 × 1 gegen 1*: left players get the
  left variant of the template (*Duell*, *Spielfeld groß*, *Kamera groß*,
  *Bauchbinde*), right players the mirrored one. A player view **follows** its
  main scene: stations, rounds, match and hearts are the main scene's, only
  the look is its own; *Neue Runde* there counts here. Deleting the main scene
  leaves its views without players. In the editor *Stationen & Ablauf* → *Wen
  zeigt die Szene?* changes the player or gives the scene stations of its own.
- **Editor** (one page per scene, laid out like OBS): the stage in the
  middle starts zoomed to fit (*Einpassen*); the status bar shows the stage
  size, the zoom in %, the mouse position and the selection in real stage
  pixels. Ctrl + mouse wheel zooms around the pointer, Space or the middle
  mouse button + drag moves the view, `0` = whole stage, `1` = 100 %, `2` =
  the selection. `?` lists all shortcuts. The panels on both sides can be
  dragged wider (double-click: standard) and folded away with the small
  arrows, both at once with Ctrl+# (Ctrl+\ on an English keyboard).
  *Ansicht* holds background, guide lines, grid, snapping and the aspect
  ratio while resizing.
  Left: *Ebenen* (layer list: drag to change the order, double-click to
  rename, hide, lock; *+ Element* palette grouped by
  player / pair / general) and *Slots & Paare* (slot count, pairs, mirror a
  player onto another slot). Right: *Element* (position and size in
  px, centre on the stage, slot/pair, the element's options, order),
  *Aussehen* (name, OBS address, layout, NES/Modern, title, language,
  background, colours) and *Stationen & Ablauf* (station and name per slot or
  the followed main scene, flow, round mode). ⛶ hides
  the admin menu for a full-window editor. One *Speichern* (Ctrl+S) stores
  the layout and the scene; unsaved work is kept as a draft in the browser.
- **Address of a scene**: *Aussehen* → *Adresse für OBS* → *Ändern* (or *⋯* →
  *Adresse ändern …*). Former addresses keep working, so nothing has to be
  changed in OBS or on the Stream Deck (plugin 0.3.1 or newer). *Freigeben*
  gives a former address up so another scene can have it.
- **Images**: *+ Element* → *Bild* opens the library (upload, pick, delete), or
  drop files from the Explorer right onto the stage. PNG, JPEG, WebP and GIF
  (animated ones too), 10 MB each, 200 in all; no SVG. An image starts in its
  real proportions and keeps them; *Einpassen*, *Deckkraft* and *Ecken
  abrunden* are under *Element*. The images are in the database, so backups
  hold them; one that a layout uses cannot be deleted.
- **Standard layouts**: a scene with a fixed built-in layout shows it as it
  is (blocks on/off under *Aussehen*). *Layout anpassen* gives the scene its own
  copy made from the matching template; blocks switched off become hidden
  elements, so the scene looks the same. *⋯* → *Auf Vorlage zurücksetzen*
  goes back to the template later; *Layout wechseln* picks another template
  or layout. A layout shared by several scenes says so and offers *Nur für
  diese Szene kopieren*; duplicating a scene copies its own layout.
- **Elements**: board, next piece, stat (score, lines, level, start level,
  Tetris rate, drought, burn, pace, gap to the opponent in points or tetrises, pieces, *zum
  Weiterkommen*), name, name tag, hearts, camera (transparent: put the OBS
  camera source behind it), difference, diff graph, tug of war (*Tauzieh-Balken*:
  grows towards the player who is behind, full at six tetrises; *Farben*: fixed
  per player, or by lead in green/red or green/neutral, a tie is neutral, every
  colour can be changed), title, round, text,
  frame, image, ranking (standings with the round mode's advance/out marks).
  *Rahmen* per element: standard (the scene's style), thin line or none
  (e.g. values inside a frame element). A name can show the *Station* instead
  of the player, a value can light up while its player leads, frames and texts
  can take the colour of a side.
- **Text size** (*Schrift*): *Stabil* (default) sizes the text for a
  reserved number of characters (*Platz für Zeichen*, e.g. 7 for a score
  up to 999,999), so it does not jump while scores grow or names change;
  only longer text gets smaller. *Fest* takes a size in px (switching to it
  keeps the size shown), *An Text anpassen* is the old behaviour. Name tags
  keep the room of the hearts while there are none. Several selected
  elements of these types are set together.
- **Size**: *Ansicht* → *Seitenverhältnis* decides whether resizing keeps the
  aspect ratio: *Auto* (playfield, next piece, camera, hearts and images keep it,
  text does not), *Halten*, *Frei*; Shift inverts it, Ctrl resizes from the
  centre. A playfield can *Strecken* (stretch to fill its box) and *An
  Spielfeld anpassen* shrinks its box to the playfield. The chain button
  links width and height when typing them.
- **Arrange bar** above the stage: align left/centre/right/top/middle/bottom
  relative to the selection, the stage, the *Schlüsselobjekt* (the element
  selected first, thick outline) or the *Rahmen rundherum*; distribute
  with equal gaps or a fixed *Abstand*; line up in a row, a column or a
  grid; give the others the key element's width/height; *Gleiche
  auswählen* / *Ganzer Slot* (the rarer ones are under *Mehr*); *Stil kopieren/einfügen* (settings without
  content, onto elements of the same type). Right click on an element
  opens a menu with these and order, lock, hide, duplicate, delete.
- **Linked slots** (*Slots & Paare* → *Verknüpfte Slots*): build one player
  and let the others follow live. Presets: *1 vs 1 gespiegelt*, *4 Viertel
  gespiegelt* (slot 1 top left, slot 2 mirrored right, slots 3/4 the same
  below, pair 2 follows pair 1), *4 Viertel gleich*, *Darunter
  gleich/gespiegelt*; or an own link (mirror ↔/↕ at the stage centre,
  offset x/y; pairs too). Copies show ⛓ and select their original;
  *Lösen* keeps them as ordinary elements.
- Elements snap to the 8 px grid (*Raster*), to other elements, the stage
  edges, guide lines and equal gaps (*Einrasten*; Alt while dragging:
  free). Dragging shows the distances to the neighbours; Alt over another
  element measures the gap to it. Shift-click or drag a frame to select
  several. Ctrl+C/V/D, Del, arrows (Shift = 8 px), Shift+Alt+H/V centre,
  Ctrl+Alt+C/V style, Ctrl+Z/Y (200 steps).
- **Flow and round mode** are set under *Stationen & Ablauf* (see "The event
  day" above).
- **Export / import** (`*.nltm-scenes.json`, format `nestrisltm/scenes` v1)
  carries only the look: layout, style, colours, blocks and the own
  layouts the scenes use, with their images. No stations, no player names, no link to a main scene. Import first shows
  what is new, identical or already there; per entry choose *als Kopie
  anlegen* / *überschreiben* / *überspringen* (layouts: *vorhandenes
  verwenden* / *ersetzen* / *als Kopie*). Everything is imported in one
  transaction (limits: 40 MB, 100 scenes, 50 layouts).
  In the desktop app *Exportieren* asks where to save the file (default:
  the Downloads folder).
- **Guide lines** (*Hilfslinien*): centre cross, thirds, safe areas (action
  safe 5 %, title safe 10 %) and own lines dragged out of the rulers at the
  top/left edge (drag back onto the ruler or double-click to remove). They
  exist only in the editor, never in the overlay or OBS.

## Command line (`nestris-ltm.exe` in the install folder)

```text
nestris-ltm.exe check                     # database, broker, HTTP port (exit code 0 = all OK)
nestris-ltm.exe configure --db-password <pw> [--db-host H --db-port P --db-user U --db-name N]
                          [--mqtt-host H --mqtt-port P --http-port P]
nestris-ltm.exe autostart on|off|status
nestris-ltm.exe set-admin-password <name> # create an admin or reset its password
nestris-ltm.exe migrate                   # create/upgrade the database, then exit
nestris-ltm.exe config-path
nestris-ltm.exe --headless                # core without GUI (console)
nestris-ltm.exe simulate game.ngf.gz --stations station-1 --names Max
nestris-ltm.exe demo-scan [--apply]       # attract-mode demo games (dry run / flag them)
nestris-ltm.exe demo-scan --suggest [--export DIR]   # identical results: demos of other ROMs
nestris-ltm.exe demo-purge [--yes]        # delete the flagged demos (dry run / for real)
NestrisLTM.exe [--minimized]              # tray app
```

## Attract-mode demo games

Left on the title screen, NES Tetris plays a demo game. Stations from 0.4.0
on recognize it and never send it (`../nestris-core/docs/STATION.md`, "Demo
detection"); the dashboard shows *Demo-Spiel* in the station's game state
while it plays and counts the skipped demos. The host also checks every
station game when it ends and when its recording arrives: a demo (same
SCORE/LINES after every piece as the known demo, level 0, never a game over)
gets `is_demo` and counts nowhere: rankings, bracket, kiosk, players,
exports, attention list, station counts. *Spiele* hides demos unless the
*Demo-Spiele* filter says otherwise; *Als Demo markieren* / *Keine Demo*
correct a decision (a game marked real stays real for later scans).

Demo games stored before this, e.g. from older stations:

1. `nestris-ltm.exe demo-scan` lists them (nothing changes).
2. `nestris-ltm.exe demo-scan --apply` flags them; check a few in *Spiele*
   with the filter *nur Demo-Spiele*.
3. `nestris-ltm.exe demo-purge`, then `demo-purge --yes` deletes them with
   their frames and recordings (back up first, see below).

Another ROM plays another demo. `demo-scan --suggest` lists results that
occur five times or more (real games never repeat exactly); `--export DIR`
saves their recordings, which `nestris demo learn` (nestris-core) turns into
a fingerprint for the stations and for `src/nestris_ltm/core/demo_fingerprints.py`.

## Offline stations (highscore station)

The highscore station (`../nestris-highscore`) runs on its own with a
local database and pushes everything to the host once a host is
configured, also days later. It needs an API token with the `stations`
scope (*Einstellungen* → *API-Tokens*); its address and token are entered
in the station's PIN menu. It does not talk to the host's MQTT broker.

- Players: the station pulls the host's players (`GET
  /api/stations/<station>/players?since=`) so they can check in there, and
  creates its new players here (`POST .../players`, by nickname, the
  nickname is the identity, same as for cards).
- Games: `PUT .../games/<game_id>` carries the station's `game_end` plus the
  nickname. It goes through the event spool like an MQTT event, so a push
  arriving while the database is down is not lost. The station decides who
  played: a later claim or a reassignment at the station replaces the player
  here, unless the game was edited in *Spiele* (crew edits on the host win).
  A game played days ago lands in the event of its start time; a flagged
  result is held for review in that event, not in the one active now.
- A game the crew deleted at the station (or a highscore reset there) is
  deleted here too, unless it was edited here.
- Recordings follow over the normal upload route.

## Files

| What | Where |
|---|---|
| Program | `C:\Program Files\NestrisLTM` |
| Configuration | `%APPDATA%\NestrisLTM\config.toml` (all keys: [config.example.toml](../config.example.toml)); contains the database password |
| Logs | `%APPDATA%\NestrisLTM\logs\nestris-ltm.log` (rotating) |
| Event spool | `%APPDATA%\NestrisLTM\spool\` (results not yet in the database) |
| Database | PostgreSQL data directory, e.g. `C:\Program Files\PostgreSQL\18\data` |
| Mosquitto | `C:\Program Files\mosquitto\mosquitto.conf`, data and log in `C:\ProgramData\mosquitto\` |

## Updates

NestrisLTM checks `github.com/oe7set/nestris-ltm` for new releases one minute
after the start and then daily (`[updates]` in the config; offline is fine).
A new version shows up as a tray balloon and on the admin page *Updates*:

1. *Updates* → read the release notes → *Version x.y.z installieren*.
2. NestrisLTM downloads the installer, checks the **signature** of the
   release (only releases signed with the Retroverse release key are
   accepted) and the installer's checksum,
3. backs up the database with `pg_dump` to `%APPDATA%\NestrisLTM\backups\`
   (the last 10 are kept),
4. starts the installer (Windows asks for admin rights once), quits, and
   the installer starts NestrisLTM again.

Running games do not block the update (starting it is a deliberate
decision); the dialog shows how many are running. Results sent meanwhile are
queued by Mosquitto and the stations. *Andere Version …* installs an older
release (rollback); if the newer version changed the database, the older
version starts blocked ("Datenbank ist neuer als diese App", see
[Database problems](#database-problems)) and offers to restore the backup
from before the update. Installing only works in the installed app, not when
started from source.

### Stations, readers and terminals (*Stationen & Geräte* → *Versionen & Updates*)

The tab *Versionen & Updates* lists every station (package version, reader
firmware) and every terminal (app version, reader firmware) next to the
newest releases of `nestris-core`, `nestris-rfid-reader` and
`nestris-terminal`.

- *Station aktualisieren* / *Leser aktualisieren*: NestrisLTM downloads the
  release (this PC needs internet once; the stations do not), verifies it
  and sends the station an update command. The station downloads the files
  from NestrisLTM, checks the signature again, installs and restarts
  (station) or flashes the reader over USB. Progress appears in the table.
  The station needs `[host] url` and a token with the scope `stations` (as
  for the recording upload); reader updates need `esptool` on the station
  (`sudo apt install esptool`).
- Also while a game runs on that station: the dialog warns, the station
  restarts and the running game is cut off (a deliberate decision). Needs
  nestris-station 0.6.0; older stations still refuse during a game.
- Terminals update themselves: hidden menu → *Updates* on the touch PC.
- Downloaded releases stay in `%APPDATA%\NestrisLTM\release-cache\`
  (delete the folder to free space).

### Station configuration (*Stationen & Geräte* → *Konfiguration*)

Stations from version 0.3.0 take their settings from here (no SSH needed):

- *Vorlage (alle Stationen)*: values for every station, e.g. capture size,
  frame rate, region, game-detection thresholds.
- Per station: own values over the template (↺ resets one). *Eigene Werte
  übertragen auf* copies a station's values to others.
- Saving sends the merged set; the station stores it and restarts its
  recognition after the running game (state *wartet auf Spielende* →
  *startet neu* → *übernommen*). A station that is offline gets it when it
  reconnects. A set the station rejects (bad value) shows *abgelehnt* with
  the reason; the station keeps running on its previous config.
- *Geräte suchen* fills the device and serial port suggestions.
- Values set in the station's env file or with `--set` win and are shown as
  *gesperrt*. The station id, broker, host URL/token and paths are never
  set from here. Contract: `nestris-core/docs/STATION.md`.

### Station performance (*Stationen & Geräte* → *Leistung*)

Per station (0.3.0+): camera and recognition frames per second against the
target, dropped and missing frames, engine time per frame, frame age, CPU,
and how many `live` messages reach this PC (lost ones are counted through
their sequence numbers). The dot is green when everything is within its
limits; the dashboard's FPS column links here. History: the last 15 minutes
since NestrisLTM started. A latency shown with a clock warning means the
station's and this PC's clocks differ (set up NTP).

## Database problems

NestrisLTM starts even when the database is not usable. The admin UI then
shows a problem screen instead of the app (also under *System → Datenbank*,
`#/database`), the tray tooltip names the problem, and `nestris-ltm.exe
check` prints the same diagnosis with solution steps. Station results wait
in the event spool and are stored once the database is back.

| Shown as | Meaning | What to do |
|---|---|---|
| *PostgreSQL nicht erreichbar* | No server answers at host:port. Retried every 1–30 s. | Start the service *postgresql-x64-18* (`services.msc`, startup type *Automatic*); check host/port; another program on 5432 (Docker, a second PostgreSQL)? |
| *Passwort falsch* | The server rejects the password. Retried only every 60 s. | Enter the password on the problem screen (*Verbindung testen*, *Speichern und verbinden*; no restart needed) or `configure --db-password`. Forgotten: see below. |
| *Anmeldung abgelehnt* | User unknown, or `pg_hba.conf` does not allow this address. | Check the user name and `pg_hba.conf`. |
| *Keine Rechte, die Datenbank anzulegen* | The database does not exist and the user may not `CREATE DATABASE`. | Use a superuser (e.g. `postgres`) or create the database once by hand. |
| *Datenbank ist neuer als diese App* (tray red) | A newer NestrisLTM migrated the database. This version writes nothing. | Install the newer version again, or restore a backup from before the update (below). |
| *Datenbank-Update fehlgeschlagen* (tray red) | A migration failed; it was rolled back, the data is unchanged. | Read the error (*Technische Details*, log); install the previous version or restore a backup. |

The connection form and the restore only work on the host itself (the
NestrisLTM window or `http://localhost:7990`) or for a signed-in admin; other
devices only see the explanation. Environment variables
`NESTRIS_LTM__DATABASE__*` override the config file; the screen warns about
them.

A German PostgreSQL install sends its login errors in the Windows code page,
which the database driver cannot read (it reports a dropped connection).
NestrisLTM then asks the server once more with its own minimal login probe,
so a wrong password still shows as *Passwort falsch* and not as *nicht
erreichbar*.

**Restoring a backup from the problem screen.** The list shows every dump in
`%APPDATA%\NestrisLTM\backups\` (the updater's `…-before-<version>.dump` and
*Backup jetzt erstellen*) with the schema version it contains; *passt* means
this app can use it. *Wiederherstellen* asks for the database name, then
renames the current database to `nestrisltm_pre_restore_<timestamp>`
(nothing is deleted), restores the dump into a new `nestrisltm` and brings it
up to the app's schema. If `pg_restore` fails, the previous database is put
back. Old `_pre_restore_` databases stay until you drop them (pgAdmin, or
`DROP DATABASE "nestrisltm_pre_restore_…";` in psql). While the database is
connected, restoring from the UI is disabled; use the manual procedure below.

### Forgotten PostgreSQL password

Only on the host, as Windows administrator. This briefly allows logins
without a password from this PC, so do it quickly and undo it:

1. Stop NestrisLTM. Copy `C:\Program Files\PostgreSQL\18\data\pg_hba.conf`,
   then open it in an editor started as administrator.
2. In the lines for `127.0.0.1/32` and `::1/128`, change the method
   (`scram-sha-256`) to `trust`. Save.
3. Restart the service *postgresql-x64-18*.
4. `& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -h 127.0.0.1 -c "ALTER USER postgres PASSWORD 'new-password';"`
5. Put the copy of `pg_hba.conf` back and restart the service again.
6. `nestris-ltm.exe configure --db-password new-password`, then start
   NestrisLTM (or enter the password on the problem screen).

## Results, exports, closing an event

*Daten → Ergebnisse* shows the podium (once the bracket is decided) and the
full highscore of the active event; *Drucken* prints it without the menu.
CSV files (`;`, UTF-8, open directly in Excel): highscore, games (the games
list's *CSV* button uses its current filters) and players; contact data only
with *Spieler mit Kontaktdaten* (that export is logged in the audit log).

*Events → Event abschließen …* on the active event: database backup (if it
fails, nothing else happens), highscore and games as CSV, end the event now,
and optionally create and activate the next event.

**Automatic backups** (*System → Datenbank*): every 15/30/60/120 minutes,
by default only while an event is active, optionally copied to a second
folder (USB stick, other disk; a missing folder is reported, the backup
itself still happens). The last 24 automatic dumps are kept; they do not
count against the 10 update/manual dumps.

## Backup and restore

All tournament data is in the PostgreSQL database. *System → Datenbank →
Backup jetzt erstellen* writes a dump to `%APPDATA%\NestrisLTM\backups\`
(the last 10 dumps are kept). For a copy on another drive, back it up before
and after every event day:

```powershell
& "C:\Program Files\PostgreSQL\18\bin\pg_dump.exe" -U postgres -Fc -f "D:\Backup\nestrisltm-$(Get-Date -f yyyyMMdd-HHmm).dump" nestrisltm
```

Restore into an empty database (NestrisLTM stopped):

```powershell
& "C:\Program Files\PostgreSQL\18\bin\createdb.exe" -U postgres nestrisltm
& "C:\Program Files\PostgreSQL\18\bin\pg_restore.exe" -U postgres -d nestrisltm "D:\Backup\nestrisltm-....dump"
```

Old events stay in the database; the active event's time window decides
what the views show. The active event is not picked by hand: it is the
event running now. Games belong to events by time alone: an event runs
from its start to its end, or, without an end, until the next event starts
(the newest event without an end is open). The games list can show any
event (*Spiele* → event filter).

## Security

**Roles.** *Einstellungen → Zugang*: each account is *Admin* or *Helfer*.
Helpers see Dashboard, Regie, Turnier (*Matches & Herzen*), Spieler, Spiele
and Ergebnisse; they can take/give hearts, start rounds, look players and
games up and assign games to players. Deleting, hiding, FIX/UNSEED, events,
settings, accounts, updates and the database stay with admins. A role change
applies at the account's next request; the last admin cannot be demoted.
*Überall abmelden* ends all other sessions of one's account; a new password
does that too. *Protokoll* filters by object, action, person, time and free
text and exports CSV.


- The admin UI needs a login; write APIs need tokens; overlays and displays
  are read-only and open on the LAN.
- The firewall rules allow ports 7990 and 1883 from the **local subnet**
  only. Run the tournament on its own network; do not forward these ports.
- Mosquitto accepts anonymous clients. On a shared network create MQTT users
  (see the comments in `mosquitto.conf`) and set `[mqtt] username/password`
  in the NestrisLTM config and the stations.

## Troubleshooting

| Symptom | Check |
|---|---|
| Tray icon orange or red, *Datenbank: …* | The tooltip and the problem screen name the cause, see [Database problems](#database-problems); `nestris-ltm.exe check` prints the same. |
| Tray icon orange, *MQTT* red | Service *Mosquitto Broker* running? `C:\ProgramData\mosquitto\mosquitto.log`. A config error stops the service: compare with `packaging\mosquitto\mosquitto.conf`. |
| Tray icon red / window says port in use | Another program (or a second NestrisLTM under another user) uses 7990: `check` names it; change `--http-port`. |
| Stations do not appear | Station `[mqtt] host` = host IP, same `topic_prefix`, firewall rule for 1883, both PCs in the same subnet. |
| Recordings missing after a game | Station `[host]` URL and token (scope `stations`), firewall rule for 7990; the station retries uploads from its queue. |
| Other PCs cannot open the admin UI | Firewall rule *NestrisLTM (HTTP)*; Windows marks the network as *Public*? The rule covers all profiles but only the local subnet. |

## Building (developers)

```powershell
winget install JRSoftware.InnoSetup      # once
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

Results: `dist\NestrisLTM\` (`NestrisLTM.exe` tray app, `nestris-ltm.exe`
CLI) and `dist\NestrisLTM-Setup-<version>.exe`. The version comes from
`pyproject.toml`; a tag `v<version>` on GitHub builds the release (see
`.github/workflows/release.yml`).

**Updating the bundled PostgreSQL/Mosquitto versions:** change `PgUrl` /
`MqUrl` in `packaging/installer.iss` and set `PgSha256` / `MqSha256` to the
SHA-256 of the new files (`Get-FileHash <file> -Algorithm SHA256`). The
PostgreSQL installer is signed by EnterpriseDB; the Mosquitto installer is
not signed upstream, so its pinned hash is the only integrity check.
