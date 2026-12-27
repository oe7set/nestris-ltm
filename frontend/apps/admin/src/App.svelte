<script lang="ts">
  import { onMount } from "svelte";
  import AttentionBell from "./components/AttentionBell.svelte";
  import CommandPalette from "./components/CommandPalette.svelte";
  import ConfirmHost from "./components/ConfirmHost.svelte";
  import NavIcon from "./components/NavIcon.svelte";
  import DatabaseProblem from "./components/DatabaseProblem.svelte";
  import Toasts from "./components/Toasts.svelte";
  import { api } from "./lib/api";
  import { attention } from "./lib/attention.svelte";
  import { i18n, t, tDynamic, type MessageKey } from "./lib/i18n.svelte";
  import { router } from "./lib/router.svelte";
  import { session } from "./lib/session.svelte";
  import { uiPrefs } from "./lib/uiPrefs.svelte";
  import Audit from "./routes/Audit.svelte";
  import Dashboard from "./routes/Dashboard.svelte";
  import Events from "./routes/Events.svelte";
  import GameDetail from "./routes/GameDetail.svelte";
  import GameNew from "./routes/GameNew.svelte";
  import Games from "./routes/Games.svelte";
  import Login from "./routes/Login.svelte";
  import ObsDock from "./routes/ObsDock.svelte";
  import Pages from "./routes/Pages.svelte";
  import PlayerDetail from "./routes/PlayerDetail.svelte";
  import Players from "./routes/Players.svelte";
  import Regie from "./routes/Regie.svelte";
  import Results from "./routes/Results.svelte";
  import Settings from "./routes/Settings.svelte";
  import Spool from "./routes/Spool.svelte";
  import StationsHub from "./routes/StationsHub.svelte";
  import Tournament from "./routes/Tournament.svelte";
  import Studio from "./routes/Studio.svelte";
  import StudioLayout from "./routes/StudioLayout.svelte";
  import StudioScreens from "./routes/StudioScreens.svelte";
  import StudioScene from "./routes/StudioScene.svelte";
  import Updates from "./routes/Updates.svelte";

  type NavItem = { route: string; href: string; label: MessageKey; also?: string[] };
  // Grouped by task: running the event, its data, the look, the system.
  const navGroups: { label: MessageKey; items: NavItem[] }[] = [
    {
      label: "nav.group.live",
      items: [
        { route: "dashboard", href: "/", label: "nav.dashboard" },
        { route: "regie", href: "/regie", label: "nav.regie" },
        { route: "tournament", href: "/tournament", label: "nav.tournament" },
      ],
    },
    {
      label: "nav.group.data",
      items: [
        { route: "players", href: "/players", label: "nav.players", also: ["player"] },
        { route: "games", href: "/games", label: "nav.games", also: ["game", "game-new"] },
        { route: "events", href: "/events", label: "nav.events" },
        { route: "results", href: "/results", label: "nav.results" },
      ],
    },
    {
      label: "nav.group.design",
      items: [{ route: "studio", href: "/studio", label: "nav.studio", also: ["studio-scene", "studio-layout", "studio-screens"] }],
    },
    {
      label: "nav.group.system",
      items: [
        { route: "stations", href: "/stations", label: "nav.stations_devices" },
        { route: "audit", href: "/audit", label: "nav.audit" },
        { route: "updates", href: "/updates", label: "nav.updates" },
        { route: "database", href: "/database", label: "nav.database" },
        { route: "spool", href: "/spool", label: "nav.spool" },
        { route: "settings", href: "/settings", label: "nav.settings" },
        { route: "pages", href: "/pages", label: "nav.pages" },
      ],
    },
  ];

  const current = $derived(router.current);

  // A helper login: Regie, Turnier (hearts), players, games, results.
  const HELPER_ROUTES = new Set(["dashboard", "regie", "tournament", "players", "games", "results"]);
  const visibleGroups = $derived(
    session.isAdmin
      ? navGroups
      : navGroups
          .map((g) => ({ ...g, items: g.items.filter((i) => HELPER_ROUTES.has(i.route)) }))
          .filter((g) => g.items.length),
  );

  $effect(() => {
    void session.refresh();
  });

  onMount(() => {
    // While the server is unreachable (no answer at all), keep asking; and
    // while the database is down under a running app, watch for its return.
    const timer = setInterval(async () => {
      if (session.me === null && !session.dbState) {
        await session.refresh();
      } else if (session.me !== null && session.dbState) {
        try {
          const health = await api<{ database: { ready: boolean } }>("/api/health");
          if (health.database.ready) session.dbRecovered();
        } catch {
          // still down
        }
      }
    }, 3000);
    return () => clearInterval(timer);
  });

  // The bell polls only while someone is signed in.
  const signedIn = $derived(session.me?.authenticated === true);
  $effect(() => {
    if (signedIn && router.current.name !== "obs-dock") return attention.start();
  });

  function isActive(item: NavItem): boolean {
    return current.name === item.route || (item.also ?? []).includes(current.name);
  }

  // Turnier in focus mode: the bracket gets the whole window.
  // Scene studio in focus mode: the editor gets the whole window (like OBS).
  const focus = $derived(
    (current.name === "tournament" && uiPrefs.tournamentFocus && current.query.get("tab") !== "matches") ||
      ((current.name === "studio-scene" || current.name === "studio-layout") && uiPrefs.studioFocus),
  );

  // Menu folded to icons: the name beside the icon under the mouse. Fixed to
  // the window, because the menu scrolls (and clips) when the window is low.
  let tip = $state<{ text: string; y: number } | null>(null);
  function showTip(target: EventTarget | null): void {
    const el = uiPrefs.navCollapsed && innerWidth > 760 ? (target as HTMLElement).closest<HTMLElement>("[data-tip]") : null;
    const r = el?.getBoundingClientRect();
    tip = el && r ? { text: el.dataset.tip ?? "", y: r.top + r.height / 2 } : null;
  }

  // Phones: the navigation folds into a menu button above the page.
  let menuOpen = $state(false);
  const currentLabel = $derived(
    navGroups.flatMap((g) => g.items).find((item) => isActive(item))?.label ?? null,
  );
  $effect(() => {
    void current.name;
    menuOpen = false;
  });

  // Quick search: Ctrl+K / ⌘K anywhere.
  let paletteOpen = $state(false);
  const palettePages = $derived(
    visibleGroups.flatMap((g) => g.items).map((i) => ({ label: t(i.label), href: i.href })),
  );
  function onGlobalKey(e: KeyboardEvent): void {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k" && session.me?.authenticated) {
      e.preventDefault();
      paletteOpen = !paletteOpen;
    } else if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === "b" && session.me?.authenticated) {
      e.preventDefault();
      uiPrefs.toggle("navCollapsed");
    } else if (e.key === "Escape") {
      menuOpen = false;
    }
  }

  // The browser tab names the page (history, screen readers, many tabs).
  $effect(() => {
    document.title = currentLabel ? `${t(currentLabel)} · NestrisLTM` : "NestrisLTM";
  });
</script>

{#if current.name === "obs-dock"}
  <!-- Inside OBS: no menu, and no login form (the plugin signs the page in). -->
  {#if session.me?.authenticated}
    <ObsDock />
  {:else}
    <div class="center muted">{t(session.me ? "obs.not_connected" : "common.loading")}</div>
  {/if}
{:else if session.me === null && session.dbState}
  <div class="gate"><DatabaseProblem onready={() => session.refresh()} /></div>
{:else if session.me === null}
  <div class="center muted">{session.error ?? t("common.loading")}</div>
{:else if !session.me.authenticated}
  <Login />
{:else}
  <a class="skip" href="#main-content" onclick={(e) => { e.preventDefault(); document.getElementById("main-content")?.focus(); }}>{t("nav.skip")}</a>
  <div class="layout" class:focus class:collapsed={uiPrefs.navCollapsed}>
    <!-- svelte-ignore a11y_no_noninteractive_element_interactions, a11y_mouse_events_have_key_events -->
    <aside
      class:open={menuOpen}
      onmouseover={(e) => showTip(e.target)}
      onmouseleave={() => (tip = null)}
      onfocusin={(e) => showTip(e.target)}
      onfocusout={() => (tip = null)}
    >
      <div class="top">
        <a class="brand" href="#/" aria-label="NestrisLTM"><span class="wide">NestrisLTM</span><span class="slim" aria-hidden="true">LTM</span></a>
        <AttentionBell />
        <button
          class="menu-btn"
          aria-expanded={menuOpen}
          aria-controls="main-nav"
          onclick={() => (menuOpen = !menuOpen)}
        >
          <span aria-hidden="true">{menuOpen ? "✕" : "☰"}</span>
          {currentLabel ? t(currentLabel) : t("nav.menu")}
        </button>
      </div>
      <button class="search-btn" data-tip={t("palette.title")} aria-label={t("palette.title")} onclick={() => (paletteOpen = true)} aria-keyshortcuts="Control+K">
        <NavIcon name="search" /> <span class="wide">{t("palette.title")}</span> <kbd class="wide">{t("keys.k_ctrl")} K</kbd>
      </button>
      <nav id="main-nav">
        {#each visibleGroups as group (group.label)}
          <span class="group"><span class="wide">{t(group.label)}</span></span>
          {#each group.items as item (item.route)}
            <a
              href={`#${item.href}`}
              class:active={isActive(item)}
              data-tip={t(item.label)}
              aria-label={t(item.label)}
              aria-current={isActive(item) ? "page" : undefined}
              onclick={() => (menuOpen = false)}><NavIcon name={item.route} /><span class="wide">{t(item.label)}</span></a
            >
          {/each}
        {/each}
      </nav>
      <div class="foot">
        <div class="lang">
          <button aria-pressed={i18n.locale === "de"} class:on={i18n.locale === "de"} onclick={() => i18n.set("de")}>DE</button>
          <button aria-pressed={i18n.locale === "en"} class:on={i18n.locale === "en"} onclick={() => i18n.set("en")}>EN</button>
        </div>
        <div class="muted small wide">
          {t("nav.signed_in", { name: session.me.name ?? "" })}
          {#if !session.isAdmin}<span class="badge">{t("roles.helper")}</span>{/if}
        </div>
        {#if session.me.kind === "session"}
          <button class="link small logout" data-tip={t("nav.logout")} aria-label={t("nav.logout")} onclick={() => session.logout()}><NavIcon name="logout" /><span class="wide">{t("nav.logout")}</span></button>
        {/if}
        <button
          class="collapse"
          data-tip={uiPrefs.navCollapsed ? t("nav.expand") : t("nav.collapse")}
          title={uiPrefs.navCollapsed ? undefined : `${t("nav.collapse")} (${t("keys.k_ctrl")}+B)`}
          aria-label={uiPrefs.navCollapsed ? t("nav.expand") : t("nav.collapse")}
          aria-expanded={!uiPrefs.navCollapsed}
          aria-controls="main-nav"
          aria-keyshortcuts="Control+B"
          onclick={() => uiPrefs.toggle("navCollapsed")}
        >
          <NavIcon name={uiPrefs.navCollapsed ? "expand" : "collapse"} /><span class="wide">{t("nav.collapse")}</span>
        </button>
      </div>
    </aside>
    <main id="main-content" tabindex="-1">
      {#if session.dbState && current.name !== "database"}
        <div class="db-banner" role="alert">
          <span class="dot bad"></span>
          <span>{t("db.banner", { title: tDynamic(`db.state.${session.dbState}.title`, session.dbState) })}</span>
          <a href="#/database">{t("db.banner_link")}</a>
        </div>
      {/if}
      {#key current.name + JSON.stringify(current.params)}
        {#if current.name === "dashboard"}
          <Dashboard />
        {:else if current.name === "players"}
          <Players />
        {:else if current.name === "player"}
          <PlayerDetail id={Number(current.params.id)} />
        {:else if current.name === "games"}
          <Games />
        {:else if current.name === "game-new"}
          <GameNew />
        {:else if current.name === "game"}
          <GameDetail id={Number(current.params.id)} />
        {:else if current.name === "events"}
          <Events />
        {:else if current.name === "results"}
          <Results />
        {:else if current.name === "tournament"}
          <Tournament />
        {:else if current.name === "regie"}
          <Regie />
        {:else if current.name === "stations"}
          <StationsHub />
        {:else if current.name === "audit"}
          <Audit />
        {:else if current.name === "settings"}
          <Settings />
        {:else if current.name === "updates"}
          <Updates />
        {:else if current.name === "studio"}
          <Studio />
        {:else if current.name === "studio-screens"}
          <StudioScreens />
        {:else if current.name === "studio-scene"}
          <!-- keyed: going from one scene to another (duplicate) loads it fresh -->
          {#key current.params.id}
            <StudioScene id={current.params.id ?? ""} />
          {/key}
        {:else if current.name === "studio-layout"}
          {#key current.params.id}
            <StudioLayout id={current.params.id ?? "new"} />
          {/key}
        {:else if current.name === "pages"}
          <Pages />
        {:else if current.name === "database"}
          <DatabaseProblem />
        {:else if current.name === "spool"}
          <Spool />
        {:else}
          <p class="muted">{t("common.not_found")}</p>
        {/if}
      {/key}
    </main>
  </div>
{/if}
<svelte:window onkeydown={onGlobalKey} />
{#if tip && uiPrefs.navCollapsed}<div class="tip" style:top="{tip.y}px" aria-hidden="true">{tip.text}</div>{/if}
{#if session.me?.authenticated && current.name !== "obs-dock"}
  <CommandPalette open={paletteOpen} onclose={() => (paletteOpen = false)} pages={palettePages} />
{/if}
<Toasts />
<ConfirmHost />

<style>
  .search-btn {
    justify-content: flex-start;
    width: 100%;
    color: var(--muted);
    font-size: 13px;
  }
  .search-btn kbd {
    margin-left: auto;
    font-size: 10px;
    border: 1px solid var(--line);
    border-radius: 4px;
    padding: 0 4px;
  }
  .skip {
    position: absolute;
    left: 8px;
    top: -40px;
    z-index: 200;
    background: var(--accent);
    color: var(--accent-ink);
    padding: 6px 12px;
    border-radius: 6px;
  }
  .skip:focus {
    top: 8px;
  }
  main:focus {
    outline: none;
  }
  .gate {
    padding: 24px 16px;
    display: grid;
    justify-items: center;
  }
  .db-banner {
    display: flex;
    gap: 10px;
    align-items: center;
    flex-wrap: wrap;
    border: 1px solid #7f1d1d;
    background: #2a1215;
    color: #fecaca;
    border-radius: 8px;
    padding: 8px 12px;
    margin-bottom: 14px;
  }
  .center {
    display: grid;
    place-items: center;
    min-height: 100vh;
  }
  .layout {
    display: grid;
    grid-template-columns: 210px 1fr;
    min-height: 100vh;
  }
  aside {
    background: #0a0f1d;
    border-right: 1px solid var(--line);
    padding: 16px 12px;
    display: flex;
    flex-direction: column;
    gap: 16px;
    position: sticky;
    top: 0;
    z-index: 25; /* the bell list and tooltips reach over the page */
    height: 100vh;
  }
  .top {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .brand {
    color: var(--accent);
    font-weight: 700;
    font-size: 19px;
    letter-spacing: 0.5px;
    padding: 0 8px;
  }
  .brand:hover {
    text-decoration: none;
  }
  nav {
    display: grid;
    gap: 2px;
    align-content: start;
    min-height: 0;
    overflow: hidden auto; /* a low window: the menu scrolls, the foot stays */
    scrollbar-width: thin;
  }
  nav a {
    display: flex;
    align-items: center;
    gap: 10px;
    color: var(--text);
    padding: 8px 10px;
    border-radius: 8px;
  }
  nav a:hover {
    background: var(--panel);
    text-decoration: none;
  }
  nav a.active {
    background: var(--panel-2);
    color: var(--accent);
  }
  nav .group {
    margin: 12px 10px 2px;
    font-size: 11px;
    letter-spacing: 1px;
    text-transform: uppercase;
    color: var(--muted);
  }
  nav .group:first-child {
    margin-top: 0;
  }
  .foot {
    margin-top: auto;
    display: grid;
    gap: 6px;
    padding: 0 8px;
  }
  .lang {
    display: flex;
    gap: 4px;
  }
  .lang button {
    padding: 2px 8px;
    font-size: 12px;
  }
  .lang button.on {
    border-color: var(--accent);
    color: var(--accent);
  }
  main {
    padding: 20px 24px 40px;
    min-width: 0;
  }
  /* Editors whose side panels run down to the window's bottom edge. */
  main:has(:global(.fill-page)) {
    padding-bottom: 12px;
  }
  .menu-btn {
    display: none;
  }
  .tip {
    position: fixed;
    z-index: 60;
    left: 62px;
    translate: 0 -50%;
    padding: 4px 10px;
    border: 1px solid var(--line);
    border-radius: 6px;
    background: var(--panel);
    font-size: 13px;
    white-space: nowrap;
    pointer-events: none;
    box-shadow: 0 4px 14px rgb(0 0 0 / 0.5);
  }
  .slim {
    display: none;
  }
  .collapse {
    color: var(--muted);
    font-size: 13px;
  }
  /* Folded to icons; phones keep their own menu. */
  @media (min-width: 761px) {
    .layout.collapsed:not(.focus) {
      grid-template-columns: 56px 1fr;
    }
    .collapsed > aside {
      padding: 12px 8px;
      gap: 10px;
    }
    .collapsed .wide {
      display: none;
    }
    .collapsed .slim {
      display: inline;
    }
    .collapsed .top {
      display: grid;
      justify-items: center;
    }
    .collapsed .brand {
      padding: 0;
      font-size: 14px;
    }
    .collapsed .search-btn,
    .collapsed .collapse,
    .collapsed .logout,
    .collapsed nav a {
      justify-content: center;
      padding: 7px 0;
    }
    .collapsed nav .group {
      height: 1px;
      margin: 5px 6px;
      background: var(--line);
    }
    .collapsed nav .group:first-child {
      display: none;
    }
    .collapsed .foot {
      padding: 0;
    }
    .collapsed .lang {
      gap: 2px;
    }
    .collapsed .lang button {
      flex: 1;
      justify-content: center;
      padding: 2px 0;
      font-size: 10px;
    }
    .collapsed .top :global(.bell .btn) {
      width: 40px;
      justify-content: center;
      padding: 4px 0;
    }
    .collapsed .top :global(.bell .count) {
      position: absolute;
      top: -6px;
      right: -6px;
    }
  }
  .layout.focus {
    grid-template-columns: 1fr;
  }
  .layout.focus > aside {
    display: none;
  }
  .layout.focus main {
    padding: 8px 12px 12px;
  }
  @media (max-width: 760px) {
    .layout {
      grid-template-columns: 1fr;
    }
    aside {
      height: auto;
      padding: 8px 12px;
      gap: 8px;
      z-index: 30;
      border-right: none;
      border-bottom: 1px solid var(--line);
    }
    .top {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .menu-btn {
      display: block;
      margin-left: auto;
      min-height: 40px;
      min-width: 0;
      flex: 0 1 auto;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .brand {
      flex: none;
    }
    aside:not(.open) nav,
    aside:not(.open) .search-btn,
    aside:not(.open) .foot,
    .collapse {
      display: none;
    }
    aside.open {
      max-height: 100vh;
      overflow-y: auto;
    }
    nav {
      grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
    }
    nav a {
      padding: 10px 12px;
    }
    nav .group {
      grid-column: 1 / -1;
    }
    .foot {
      padding-bottom: 8px;
    }
    main {
      padding: 12px 12px 96px;
    }
  }
</style>
