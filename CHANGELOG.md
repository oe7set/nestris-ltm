# Changelog

The section of a version is the text of its GitHub release and what the
built-in updater shows before installing (`.github/scripts/release_notes.py`).

## 0.15.0

- **Players without a card.** *Regie* → *Spieler eintragen* puts a player on a
  station by hand, known or new. Overlay and Stream Deck show the name, games
  count as with a card. The entry stays until a card comes or it is removed.
- **The overlay always names the player who is there.** A new card shows its
  name at once, also beside the finished game of the player before.
- **Images in the studio.** Upload PNG, JPEG, WebP or GIF or drop them onto
  the stage; size, fit, opacity and round corners can be set. Backups and
  exports hold them.
- **The address of a scene can be changed.** The former address keeps working:
  nothing to change in OBS. On the Stream Deck this needs version 0.3.1 of the
  *NestrisLTM* plugin.
- **Tug of war in the colours of the lead**: green for the leader and red or
  neutral for the other player, as an option; every colour can be changed.
- **More room in the studio.** The stage uses the full height, the side panels
  can be resized and folded away, one line of tools. Layers can be dragged
  into order and renamed; *?* shows all shortcuts.
- **The main menu folds to icons** (*Menü einklappen*, Ctrl+B).
- Database: migrations 0017 to 0019 (run by themselves on the first start).

## 0.14.0

- **Regie by station.** The page shows who plays on which station against
  whom, with live score, hearts and *Neue Runde*, and which matches are left
  (running, ready, player missing, open, waiting for a winner). *Neue Runde*
  moves on every scene that shows the two stations. Scene addresses, preview
  and flow moved to the *Szenen-Studio*.
- **Player views** (*Einzelanzeigen*): one player full screen who still knows
  the opponent (name, station, score, gap, hearts, small board). One click
  creates them for all players of a scene. They follow the main scene, so
  rounds, matches and hearts are never counted twice.
- **15 new templates**: *Duell*, *Spielfeld groß*, *Kamera groß* and
  *Bauchbinde* for one player with opponent, each left and right; *Arena*,
  *WM klassisch*, *WM mit Kameras außen*, *WM ohne Kameras*, *Kamera groß* and
  two *Bauchbinden* for 1 vs 1.
- **The OBS plugin *NestrisLTM* is part of this setup.** When OBS (31.1 or
  newer, 64 bit) is on the PC, the setup offers to install it; restart OBS
  afterwards. OBS then has a source **NestrisLTM** (pick a scene, player view,
  the highscore or the bracket from a list) and a dock with hearts and scenes.
- **Clearer studio**: scenes are grouped with their player views, a new scene
  is made in three steps, the editor has the tabs *Element*, *Aussehen* and
  *Stationen & Ablauf*.
- New element *Tauzieh-Balken*; names can show the station, values can light
  up for the leader, the gap can be shown in tetrises.
- With *Verlierer automatisch erkennen* two scenes showing the same games no
  longer take two hearts.
- Database: migration 0016 (runs by itself on the first start).

## 0.13.0

- **Hearts per station for the Stream Deck.** The control API lists the
  stations with the player whose card is on them and that player's hearts,
  and changes the hearts by station: no scene has to be picked any more, and
  the match is found by itself. Needed by version 0.2 of the *NestrisLTM*
  Stream Deck plugin.

## 0.12.0

- **Stream Deck plugin *NestrisLTM*** (`nestris-streamdeck`): for its keys the
  token scope `control` can now read all scenes at once
  (`GET /api/control/state`), reset a slot and switch the next round between
  manual and automatic. Names on the keys follow the cards at the stations.
- **NestrisLTM in OBS** (prepared: the OBS plugin itself is not released yet
  and not part of this setup). With the plugin OBS has a source **NestrisLTM**: pick a scene, the highscore, the bracket or
  a start/break/end screen from a list, no more copying addresses. The dock
  **NestrisLTM** in OBS takes and gives hearts, switches OBS scenes and adds
  sources; *OBS einrichten* creates finished OBS scenes for everything and
  never changes existing ones.
- **Start, break and end screen** (*Szenen-Studio* → *Start / Pause / Ende*):
  text, countdown, top highscores, next match and rotating logos.

## 0.11.0

- **The active event follows the clock.** There is no *Aktivieren* button
  any more: the active event is the one running now (from its start to its
  end, or until the next event starts). A new event becomes active when its
  start comes; in a gap between events no event is active. *Event
  abschließen → Nächstes Event anlegen* only creates it. The running event
  cannot be deleted (change its time window first).
- **Event game counts leave out attract-mode demos**, like the games list.
- Station uploads: nestris-station 0.6.1 no longer lets one recording the
  host does not know block all newer ones.

## 0.10.0

- **Events end when the next one starts.** Games belong to events by time
  alone: an event without an end now runs only until the next event starts
  (before, an open event also counted every later game, so old events
  overlapped the new ones). *Events* shows the effective end ("bis zum
  Beginn des nächsten Events"), as do the dashboard and the results page.
  This applies to all games, highscore-station games included.
- **Games list: pick any event.** The event filter lists every event (with
  its time window), not only the active one and *alle Zeiten*. Hiding games
  acts on the event shown.
- **Cheat/validation holds use the game's own event** (by its start time),
  no longer the active event.
- **Updates while games run.** The app update and station/reader updates
  start even during a game; the dialog warns instead of refusing. Station
  updates during a game need nestris-station 0.6.0.
- **Version fix:** 0.9.0 still reported itself as 0.8.0 (health, updater);
  the release workflow now checks the app's version as well.

## 0.9.0

- **Computer readings on the *Leistung* tab** (Stationen & Geräte): every
  station card has a new *Rechner* section with the CPU clock (average and a
  bar per core, a red *gedrosselt* badge when a busy CPU is held below its
  full clock), CPU and graphics temperature, power draw where the hardware
  measures it (else *nicht messbar* with the TDP), memory and swap, waiting
  time for CPU/memory/disk (pressure), load 1/5/15, the CPU use of the
  station and its ffmpeg, free space for recordings, uptime and CPU model,
  plus a clock and temperature history. The traffic lights stay on this tab;
  the dashboard is unchanged. Needs nestris-station 0.5.0 (older stations
  show a hint).

## 0.8.0

- **Sync API for offline stations** (the new highscore station): `GET
  /api/stations/<station>/ping`, `GET …/players?since=` (changed players,
  deleted ones included), `POST …/players` (get-or-create by nickname) and
  `PUT …/games/<game_id>` (a finished game with its nickname, or its
  deletion). Token scope `stations`. Games go through the event spool; the
  station's player choice replaces the stored one unless the crew edited the
  game here; a flagged game is held in the event it was played in. See
  *Offline stations* in `docs/OPERATIONS.md`. Needed for nestris-highscore
  (the station's settings menu, tab HOST: address of this PC with port 7990
  and an API token with scope `stations`).

## 0.7.0

- **Scene studio: no more double frames.** Next piece, versus, ranking and
  diff graph of own layouts were framed twice in OBS (and in the studio,
  where it was barely visible when zoomed out). Every element with a box
  now has *Rahmen*: standard, thin line or none.
- **Text sizes no longer jump.** Scores, names, title and round are sized
  for a reserved number of characters (*Stabil*, the new default for all
  layouts), so they stay the same while scores grow or names change; only
  longer text shrinks. *Fest* takes a size in px, *An Text anpassen* is the
  old behaviour. Name tags keep the room of the hearts and no longer cut
  the name off. Several elements can be set at once.
- **Resizing**: *Verhältnis Auto / Halten / Frei* under the stage (Shift
  inverts, Ctrl from the centre), snapping can be switched off. A playfield
  can stretch to fill its box; *An Spielfeld anpassen* shrinks the box to it.
- **Linked slots**: build one player, the others follow live, mirrored or
  moved — presets *1 vs 1 gespiegelt*, *4 Viertel gespiegelt/gleich*,
  *Darunter gleich/gespiegelt* or an own link; pairs follow too.
- **Arranging**: a bar above the stage aligns to the selection, the stage,
  the key element or the frame around; distributes with equal or fixed
  gaps; lines up as row, column or grid; same width/height; select alike;
  copy/paste a style. Distances to the neighbours while dragging, snapping
  to equal gaps, Alt over an element measures, right-click menu.

## 0.6.0

- **Attract-mode demo games** (the console's demo on the title screen) no
  longer count: games from older stations that replay the known demo are
  flagged when they end or their recording arrives and are hidden from
  rankings, bracket, kiosk, player stats, exports and counts. The dashboard
  shows *Demo-Spiel* in a station's game state while the demo plays (station
  0.4.0+, which never sends demos at all) and how many demos it skipped.
- *Spiele*: filter *Demo-Spiele* (hidden / only / included), badge *Demo*,
  bulk actions *Als Demo markieren* and *Keine Demo*.
- `nestris-ltm demo-scan [--apply | --suggest --export DIR]` and
  `nestris-ltm demo-purge [--yes]` find, flag and delete the demo games
  already stored.
- Database migration 0015 (`games.is_demo`, `games.demo_reason`).

## 0.5.1

- **Terminal API** for the new card functions of the Retroverse Terminal
  (0.3.0b3): `GET /api/terminal/v1/players?q=` finds players by nickname or
  name (only nicknames are returned) to give a player a new card, and
  `DELETE /api/terminal/v1/card/{uid}` forgets a card so it counts as new
  again (the terminal's clear mode; the player keeps the games). Both are
  recorded in the audit log.

## 0.5.0

- **Scene studio rebuilt, like OBS**: one editor per scene with the
  1920 × 1080 stage in the middle, zoomed to fit; the status bar shows the
  stage size, zoom, mouse position and selection in real pixels. Ctrl +
  mouse wheel zooms, Space or the middle mouse button pans. Layers and the
  element palette on the left, properties (in px), the scene's look and its
  stations on the right, one *Speichern* for everything. ⛶ hides the admin
  menu.
- **Every standard layout can be adapted**: *Layout anpassen* gives a scene
  its own copy of the matching template (single, single compact, 1 vs 1,
  1 vs 1 with cameras, 2 × 1 vs 1, 2 × 1 vs 1 in quadrants, 4 players);
  *Auf Vorlage zurücksetzen* goes back. The templates were measured from the
  built-in layouts, so an adapted scene looks the same.
- **New scenes start from a template**, grouped by player count. New:
  *4 Spieler: alle gegen alle (Viertel)*, a quadrant per player with a
  ranking in the middle and the round modes.
- **New elements**: ranking, the stat *zum Weiterkommen*, stats and names
  without their own frame (inside a frame element, like the built-in stats
  panels).
- Duplicating a scene also copies its own layout. Database migration 0014.

## 0.4.3

- **Build**: Python is pinned to 3.13 (`.python-version`). GitHub's runners moved
  to 3.15, where the built app no longer started. 0.4.2 never left the build.
- **Flagged results wait for review**: a game the station reports with a
  failed validation or a cheat is hidden in the active event as it arrives,
  with the reason in *Spiele*. Unhiding it releases it. Hidden games no longer
  count towards a player's best score or the profile statistics.

## 0.4.1

- **Games: score filter**: *Score ab* / *Score bis* (inclusive) in the
  filters; accepts `250000`, `250.000`, `250k` or `1,5m`. The CSV export and
  previous/next game follow the filter.
- **Sorting**: click a column header in *Spiele* (start, player, score,
  lines, level, Tetris rate, duration) or *Spieler* (nickname, games, best,
  best in the event, last played; also *angelegt*) to sort, click again to
  turn the direction. On phones a sort menu with a direction button. The
  sort stays in the address, so links and reloads keep it. *Spieler* has a
  new column *Zuletzt gespielt*.
- **Portrait display** for a screen turned upright (9:16, e.g. 1080×1920):
  `/view/highscore?layout=portrait`, highscore on top, the bracket below,
  zoomed automatically so the whole tree is visible (8 to 64 players). Listed
  in the page overview and under *Einstellungen* → *Highscore-Anzeige*.

## 0.4.0

- **Database problems explained**: instead of a raw error the app shows
  what is wrong (PostgreSQL not reachable, wrong password, login rejected,
  no right to create the database, database newer than this app, failed
  update) with solution steps. On the host the connection can be tested and
  changed without a restart. A database left by a newer version blocks
  writing and offers its backups (with the schema each contains) for a
  restore; the current database is renamed, never deleted. Tray tooltip,
  status page and `nestris-ltm check` say the same.
- **Needs attention**: a bell in the menu and a dashboard card list what
  needs a look (broker down, stations gone, failed results, games without
  a player, suspected cheats, no event, new players, update), each a link
  to the fix; optional sound. New page *Fehlgeschlagene Ergebnisse* (retry
  or discard). FIX lists what is still open.
- **Games and players**: multi-select with bulk actions (delete, hide/show,
  assign, unassign; delete/restore players), undo in the message for
  reversible actions, CSV export with the current filters.
- **Phone layout**: menu button, lists as cards, foldable filters.
- **Tournament bracket**: help folded away, *Fokus* and *Vollbild*, the
  console's player list can be hidden, zoom and *FIT* for the whole tree.
- **Regie**: station state per slot, open the slot's game or assign its
  player, keys 1–9 / N / ?, hearts with undo.
- **Results** page (podium, highscore, print), CSV exports, *Event
  abschließen* (backup, exports, end, next event), automatic backups
  (optionally copied to a second folder).
- **Helper role** for the event-day crew (Regie, hearts, looking up,
  assigning); admins keep deleting and configuring. *Überall abmelden*; a
  deleted admin or an old password no longer keeps a session.
- **Audit log** filters (object, action, person, time, text) and CSV.
- Quick search (Ctrl+K), previous/next game, in-app confirmations instead
  of browser dialogs, warnings before losing unsaved edits, accessibility
  fixes.
- The database is migrated on the first start (two new revisions). Going
  back to 0.3.x afterwards shows "Datenbank ist neuer als diese App" with
  the backup from before the update to restore.

## 0.3.1

- **Station configuration from here** (*Stationen & Geräte* →
  *Konfiguration*, stations 0.3.0+): a template for all stations plus
  per-station values (capture size and rate, recognition size, region,
  game-detection thresholds, live rate, recordings, reader). Saving sends
  them; the station applies them after the running game and reports
  *übernommen*, *wartet auf Spielende* or *abgelehnt* with the reason.
  Device suggestions via *Geräte suchen*; values pinned on the station are
  shown as locked.
- **Station performance** (*Stationen & Geräte* → *Leistung*): camera and
  recognition FPS, dropped and missing frames, engine time, CPU, and how
  many live messages arrive here (losses, latency), with a 15-minute history.
  The dashboard's FPS column shows a traffic light.
- **The scene flow follows the tournament**: before FIX every scene shows
  the current game of each station (qualifying), FIX switches them to
  rounds with hearts and starts round 1 fresh, UNSEED goes back. Per scene
  it can be set to *always qualifying* or *always rounds*; whether the next
  round starts by itself is one global switch.
- **New page *Regie*** (control room) replaces *Szenen* and *Matches*: the
  phase with FIX, per scene flow and mode, the live slots with hearts − / +,
  the match per pair, next round, reset slot.
- **Tournament phase everywhere**: a banner on *Regie*, *Turnier* and the
  dashboard shows qualifying or fixed, with FIX / UNSEED right there.
- ***Turnier*** has the tabs *Turnierbaum* (the console) and *Matches &
  Herzen*.
- ***Einstellungen*** has tabs: *Turnier & Szenen* (hearts defaults, also
  before FIX; next round), *Highscore-Anzeige* (font size, autoscroll,
  effects, banners, transparency, celebration, scroll, addresses; moved out
  of the tournament console) and *Zugang* (admins, tokens).
- ***Stationen & Geräte*** is one page with the tab *Versionen & Updates*.
- Scene export is look-only again (no flow or mode).

## 0.2.1

- **Qualifying scenes**: a scene's flow can be *Quali*: every slot always
  shows the current game of its station (board, score, stats, difference);
  after game over the result stays until the next game starts there. No
  rounds, no hearts; the overlay shows QUALI instead of the round.

## 0.2.0

First stable release of the new NestrisLTM, the host app of the Retroverse
NES Tetris tournament. It replaces the old NestrisLTM and TournamentHigscore.

- **Stations**: live data, game start/end and cheats over MQTT (durable,
  nothing is lost when the database or the app is down), recordings uploaded
  by the stations, replay of every game.
- **Admin** (Svelte, German/English): players, games (edit, assign, hide,
  manual entry, NGF import), events, stations, audit log, API tokens,
  diagnostics with live log; stay signed in.
- **Highscore and tournament**: the TournamentHigscore kiosk with all
  animations, bracket 2–64 players with byes, FIX/UNSEED.
- **Hearts in the 1 vs 1**: after FIX every match is played for hearts
  (default 2, per match adjustable); at 0 hearts the opponent advances in the
  bracket, undo at any time; optional automatic loser detection; page
  *Matches*.
- **OBS overlays**: scenes with fixed URLs, rounds with frozen scores (every
  pair of a scene plays its own rounds), layouts single, 1 vs 1, 2 × 1 vs 1,
  4 players, replay, and new 16:9 layouts with camera areas
  (`1v1_cam`, `2x1v1_cam`); pixel hearts; the NES style like NestrisChamps
  is the standard for every scene.
- **Scene studio**: gallery with live preview images, an editor with a large
  live preview (style, colours, blocks, stations), duplicate, guide lines,
  export/import of the look of scenes (no stations or names).
- **Layout builder**: own overlay layouts by drag and drop on 1920×1080, from
  a template or blank (snapping, align, layers, mirror a player, undo/redo);
  they work like the built-in layouts (pairs, rounds, hearts).
- **Stream Deck**: token scope `control`, hearts and rounds per URL; the
  plugin action *NestrisLTM Herzen* shows the real hearts.
- **Player terminal API** for the Retroverse Terminal (registration, player
  page, self-reported scores).
- **Devices**: stations, terminals and card readers with versions; stations
  and their readers are updated from here (stations need no internet).
- **Updates**: checks GitHub, installs on a click after a database backup;
  only releases signed with the Retroverse key are accepted.
- **Installer**: installs or reuses PostgreSQL and Mosquitto, firewall rules,
  autostart in the tray.
