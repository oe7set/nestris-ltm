<script lang="ts">
  import { session } from "../lib/session.svelte";
  import ErrorBox from "../components/ErrorBox.svelte";
  import { onMount } from "svelte";
  import BulkBar from "../components/BulkBar.svelte";
  import Modal from "../components/Modal.svelte";
  import Pager from "../components/Pager.svelte";
  import PlayerPicker from "../components/PlayerPicker.svelte";
  import SortHeader from "../components/SortHeader.svelte";
  import { api, buildUrl } from "../lib/api";
  import { dateTime, duration, num, parseScore, pct } from "../lib/format";
  import { defaultDir, nextSort, readSort, sortParams, type SortState } from "../lib/listSort";
  import { format, i18n, t, tDynamic } from "../lib/i18n.svelte";
  import { router } from "../lib/router.svelte";
  import { saveGameNav } from "../lib/gameNav";
  import { poll } from "../lib/poll";
  import { Selection } from "../lib/selection.svelte";
  import { errorText, toasts } from "../lib/toast.svelte";
  import type { EventOption, Game, Page, StationRow } from "../lib/types";

  type BulkAction = "delete" | "hide" | "unhide" | "assign" | "unassign" | "demo" | "not_demo";

  const LIMIT = 50;
  const SORTS = ["started_at", "player", "score", "lines", "level", "trt", "duration"] as const;
  const TEXT_SORTS = ["player"];
  const SORT_LABELS: Record<(typeof SORTS)[number], string> = {
    started_at: "games.started",
    player: "games.player",
    score: "games.score",
    lines: "games.lines",
    level: "games.levels",
    trt: "games.trt",
    duration: "games.duration",
  };
  const query = router.current.query;
  // "": the active event, "all": every game, else an event id.
  let scope = $state(query.get("all") === "true" ? "all" : (query.get("event") ?? ""));
  const allTime = $derived(scope === "all");
  const scopeEvent = $derived(scope !== "" && scope !== "all" ? Number(scope) : null);
  let eventOptions = $state<EventOption[]>([]);
  const activeEvent = $derived(eventOptions.find((e) => e.is_active) ?? null);
  let station = $state(query.get("station") ?? "");
  let status = $state(query.get("status") ?? "");
  let unassigned = $state(query.get("unassigned") === "true");
  let flagged = $state(query.get("flagged") === "true");
  let hidden = $state(query.get("hidden") ?? "");
  // "": no demos (default), "only": just the attract-mode demos, "include": both.
  let demo = $state(query.get("demo") ?? "");
  let sort = $state<SortState>(readSort(query, SORTS, "started_at", TEXT_SORTS));
  let q = $state(query.get("q") ?? "");
  let minText = $state(query.get("min_score") ?? "");
  let maxText = $state(query.get("max_score") ?? "");
  let offset = $state(Number(query.get("offset") ?? 0));
  let page = $state<Page<Game> | null>(null);
  let stations = $state<StationRow[]>([]);
  let timer: ReturnType<typeof setTimeout> | undefined;
  let importing = $state(false);
  let importFile = $state<File | null>(null);
  let importPlayer = $state<number | null>(null);
  let importBusy = $state(false);
  // Phones: the filters fold away behind a button (the search stays).
  let filtersOpen = $state(false);

  const selection = new Selection<Game>();
  let confirmDelete = $state(false);
  let assigning = $state(false);
  let assignPlayer = $state<number | null>(null);
  let bulkBusy = $state(false);
  let pageBox = $state<HTMLInputElement>();

  const rows = $derived(page?.items ?? []);
  const pageState = $derived(selection.pageState(rows));
  const minScore = $derived(parseScore(minText));
  const maxScore = $derived(parseScore(maxText));
  // undefined: not a score; a range the wrong way round is no filter either.
  const scoreRangeBad = $derived(
    typeof minScore === "number" && typeof maxScore === "number" && minScore > maxScore,
  );
  const defaultSort = $derived(sort.key === "started_at" && sort.dir === "desc");
  const activeFilters = $derived(
    [
      scope !== "", station !== "", status !== "", hidden !== "", demo !== "", !defaultSort, unassigned, flagged,
      minScore !== null, maxScore !== null,
    ].filter(Boolean).length,
  );
  /** The filter as the API takes it (list, CSV, new-games check). */
  const filterQuery = $derived({
    all_time: allTime, event_id: scopeEvent, station_id: station, status, unassigned, flagged,
    hidden: hidden === "" ? null : hidden === "hidden", q,
    min_score: minScore ?? null, max_score: maxScore ?? null,
    demo: demo === "" ? "exclude" : demo,
  });

  $effect(() => {
    if (pageBox) pageBox.indeterminate = pageState === "some";
  });

  async function runImport(): Promise<void> {
    if (!importFile) return;
    importBusy = true;
    try {
      const params = new URLSearchParams();
      if (importPlayer !== null) params.set("player_id", String(importPlayer));
      const response = await fetch(`/api/games/import?${params}`, {
        method: "POST",
        body: await importFile.arrayBuffer(),
        headers: { "Content-Type": "application/octet-stream" },
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : response.statusText);
      toasts.ok(t("games.imported", { n: body.games.length }));
      importing = false;
      importFile = null;
      importPlayer = null;
      await load();
    } catch (e) {
      toasts.error(e);
    } finally {
      importBusy = false;
    }
  }

  let loadError = $state<string | null>(null);

  async function load(): Promise<void> {
    // A half-typed score waits until it is a number again.
    if (minScore === undefined || maxScore === undefined || scoreRangeBad) return;
    router.setQuery({
      all: allTime, event: scopeEvent, station, status, unassigned, flagged, hidden, q, demo,
      min_score: minScore, max_score: maxScore,
      ...sortParams(sort, "started_at", TEXT_SORTS), offset: offset || null,
    });
    try {
      loadError = null;
      newCount = 0;
      page = await api<Page<Game>>("/api/games", {
        query: { ...filterQuery, sort: sort.key, dir: sort.dir, limit: LIMIT, offset },
      });
      saveGameNav({ ids: page.items.map((g) => g.id), back: location.hash });
    } catch (e) {
      loadError = errorText(e);
    }
  }

  const csvUrl = $derived(buildUrl("/api/export/games.csv", filterQuery));

  // New games arrive all the time; the list does not jump under the
  // operator's hands, it offers them instead.
  let newCount = $state(0);

  async function checkNew(): Promise<void> {
    if (!page || offset !== 0 || !defaultSort) return;
    try {
      const head = await api<Page<Game>>("/api/games", {
        query: { ...filterQuery, limit: 1, offset: 0 },
      });
      newCount = Math.max(0, head.total - page.total);
    } catch {
      // the next check will tell
    }
  }

  function showNew(): void {
    newCount = 0;
    void load();
  }

  function reload(): void {
    offset = 0;
    // Other filters show other games: a selection made before would be invisible.
    selection.clear();
    void load();
  }

  function searchSoon(): void {
    clearTimeout(timer);
    timer = setTimeout(reload, 250);
  }

  function sortBy(key: string): void {
    sort = nextSort(sort, key, TEXT_SORTS);
    offset = 0;
    void load();
  }

  function sortKeyChanged(key: string): void {
    sort = { key, dir: defaultDir(key, TEXT_SORTS) };
    offset = 0;
    void load();
  }

  function turnSort(): void {
    sort = { key: sort.key, dir: sort.dir === "asc" ? "desc" : "asc" };
    offset = 0;
    void load();
  }

  function toggleRow(g: Game): void {
    if (!selection.toggle(g)) toasts.error(t("bulk.limit", { max: selection.max }));
  }

  function togglePage(): void {
    selection.setMany(rows, pageState !== "all");
  }

  async function bulk(action: BulkAction, extra: Record<string, unknown> = {}): Promise<void> {
    bulkBusy = true;
    const ids = selection.ids;
    const before = selection.rows.map((g) => ({ id: g.id, player_id: g.player_id }));
    try {
      const res = await api<{ affected: number }>("/api/games/bulk", {
        method: "POST",
        body: { ids, action, ...hideEvent(action), ...extra },
      });
      const text = format(tDynamic(`bulk.done.${action}`, action), { n: res.affected });
      const undo = undoFor(action, ids, before);
      if (undo) toasts.withAction(text, { label: t("common.undo"), run: undo });
      else toasts.ok(text);
      if (action === "delete") selection.forget(ids);
      else selection.clear();
      confirmDelete = false;
      assigning = false;
      assignPlayer = null;
      await load();
    } catch (e) {
      toasts.error(e);
    } finally {
      bulkBusy = false;
    }
  }

  /** Hiding acts on the event the list shows, not always the active one. */
  function hideEvent(action: BulkAction): { event_id?: number } {
    return (action === "hide" || action === "unhide") && page?.event ? { event_id: page.event.id } : {};
  }

  /** How to take a bulk action back (deleting cannot be undone). */
  function undoFor(
    action: BulkAction,
    ids: number[],
    before: { id: number; player_id: number | null }[],
  ): (() => Promise<void>) | null {
    const post = (body: Record<string, unknown>) => api("/api/games/bulk", { method: "POST", body });
    if (action === "hide" || action === "unhide") {
      const event = hideEvent(action);
      return async () => {
        await post({ ids, action: action === "hide" ? "unhide" : "hide", ...event });
        toasts.ok(t("common.undone"));
        await load();
      };
    }
    if (action === "demo" || action === "not_demo") {
      return async () => {
        await post({ ids, action: action === "demo" ? "not_demo" : "demo" });
        toasts.ok(t("common.undone"));
        await load();
      };
    }
    if (action === "assign" || action === "unassign") {
      return async () => {
        // Back to each game's own previous player.
        const groups = new Map<number | null, number[]>();
        for (const g of before) groups.set(g.player_id, [...(groups.get(g.player_id) ?? []), g.id]);
        for (const [playerId, gameIds] of groups) {
          await post(playerId === null ? { ids: gameIds, action: "unassign" } : { ids: gameIds, action: "assign", player_id: playerId });
        }
        toasts.ok(t("common.undone"));
        await load();
      };
    }
    return null;
  }

  function label(g: Game): string {
    const who = g.player_nickname ?? g.card_name ?? t("games.unassigned");
    return `${dateTime(g.started_at, i18n.locale)} · ${who} · ${num(g.score, i18n.locale)}`;
  }

  onMount(() => {
    void load();
    api<StationRow[]>("/api/stations").then((s) => (stations = s)).catch(() => {});
    api<EventOption[]>("/api/events/options").then((e) => (eventOptions = e)).catch(() => {});
    return poll(checkNew, 10_000);
  });
</script>

<div class="row head">
  <h1>{t("games.title")}</h1>
  <span class="spacer"></span>
  {#if session.isAdmin}
    <a class="button" href={csvUrl} download>CSV</a>
    <button onclick={() => (importing = true)}>{t("games.import")}</button>
    <a class="button primary" href="#/games/new">+ {t("games.new")}</a>
  {/if}
</div>

{#if importing}
  <Modal title={t("games.import")} dirty={importFile !== null} onclose={() => (importing = false)}>
    <p class="hint">{t("games.import_hint")}</p>
    <label class="field">
      {t("games.import_file")}
      <input type="file" accept=".ngf,.gz" onchange={(e) => (importFile = e.currentTarget.files?.[0] ?? null)} />
    </label>
    <div class="field-like">
      <span class="muted small">{t("games.import_player")}</span>
      <PlayerPicker value={importPlayer} onselect={(p) => (importPlayer = p.id)} />
    </div>
    {#snippet footer()}
      <button onclick={() => (importing = false)}>{t("common.cancel")}</button>
      <button class="primary" disabled={!importFile || importBusy} onclick={runImport}>{t("games.import")}</button>
    {/snippet}
  </Modal>
{/if}

{#if newCount > 0}
  <button class="new-games" onclick={showNew}>↑ {t("games.new_since", { n: newCount })}</button>
{/if}

<div class="row searchbar">
  <input type="search" placeholder={t("games.q")} bind:value={q} oninput={searchSoon} />
  <button class="filter-toggle" aria-expanded={filtersOpen} onclick={() => (filtersOpen = !filtersOpen)}>
    {activeFilters ? t("list.filters_n", { n: activeFilters }) : t("list.filters")}
  </button>
</div>

<div class="row filters" class:open={filtersOpen}>
  <select bind:value={scope} onchange={reload} aria-label={t("games.scope")}>
    <option value="">{t("games.scope_active")}{activeEvent ? `: ${activeEvent.name}` : ""}</option>
    {#each eventOptions as e (e.id)}
      <option value={String(e.id)}>{t("games.scope_event", { event: e.name })} ({dateTime(e.starts_at, i18n.locale)} – {e.window_end ? dateTime(e.window_end, i18n.locale) : t("events.open_end")}){e.is_active ? ` · ${t("events.active")}` : ""}</option>
    {/each}
    <option value="all">{t("games.all_time")}</option>
  </select>
  <select bind:value={station} onchange={reload} aria-label={t("games.station")}>
    <option value="">{t("games.station")}: {t("common.all")}</option>
    {#each stations as s (s.id)}<option value={s.id}>{s.name ?? s.id}</option>{/each}
  </select>
  <select bind:value={status} onchange={reload} aria-label={t("games.status")}>
    <option value="">{t("games.status")}: {t("common.all")}</option>
    {#each ["live", "finished", "abandoned"] as s (s)}<option value={s}>{tDynamic(`games.status.${s}`, s)}</option>{/each}
  </select>
  <select bind:value={hidden} onchange={reload} aria-label={t("games.visibility")} disabled={allTime}>
    <option value="">{t("games.visibility")}: {t("common.all")}</option>
    <option value="visible">{t("games.visible")}</option>
    <option value="hidden">{t("games.hidden")}</option>
  </select>
  <select bind:value={demo} onchange={reload} aria-label={t("games.demo_filter")} title={t("games.demo_hint")}>
    <option value="">{t("games.demo_filter")}: {t("games.demo_exclude")}</option>
    <option value="only">{t("games.demo_only")}</option>
    <option value="include">{t("games.demo_include")}</option>
  </select>
  <span class="sort-pick">
    <select value={sort.key} onchange={(e) => sortKeyChanged(e.currentTarget.value)} aria-label={t("list.sort")}>
      {#each SORTS as key (key)}<option value={key}>{t("list.sort")}: {tDynamic(SORT_LABELS[key], key)}</option>{/each}
    </select>
    <button
      class="sort-dir"
      onclick={turnSort}
      aria-label={sort.dir === "asc" ? t("list.sort_asc") : t("list.sort_desc")}
      title={sort.dir === "asc" ? t("list.sort_asc") : t("list.sort_desc")}>{sort.dir === "asc" ? "▲" : "▼"}</button
    >
  </span>
  <span class="score-range" title={t("games.score_hint")}>
    <input
      inputmode="numeric"
      placeholder={t("games.min_score")}
      aria-label={t("games.min_score")}
      aria-invalid={minScore === undefined || scoreRangeBad}
      bind:value={minText}
      oninput={searchSoon}
    />
    <span aria-hidden="true">–</span>
    <input
      inputmode="numeric"
      placeholder={t("games.max_score")}
      aria-label={t("games.max_score")}
      aria-invalid={maxScore === undefined || scoreRangeBad}
      bind:value={maxText}
      oninput={searchSoon}
    />
  </span>
  <label class="check"><input type="checkbox" bind:checked={unassigned} onchange={reload} /> {t("games.unassigned")}</label>
  <label class="check"><input type="checkbox" bind:checked={flagged} onchange={reload} /> {t("games.flagged")}</label>
</div>

{#if loadError}<ErrorBox text={loadError} onretry={() => void load()} />{/if}
<div class="table-wrap">
  <table class="table-cards">
    <thead>
      <tr>
        <th class="sel">
          <input
            type="checkbox"
            bind:this={pageBox}
            checked={pageState === "all"}
            disabled={!rows.length}
            onchange={togglePage}
            aria-label={t("bulk.select_page")}
            title={t("bulk.select_page")}
          />
        </th>
        <SortHeader key="started_at" label={t("games.started")} {sort} onsort={sortBy} />
        <SortHeader key="player" label={t("games.player")} {sort} onsort={sortBy} />
        <th>{t("games.station")}</th>
        <SortHeader key="score" label={t("games.score")} {sort} onsort={sortBy} num />
        <SortHeader key="lines" label={t("games.lines")} {sort} onsort={sortBy} num />
        <SortHeader key="level" label={t("games.levels")} {sort} onsort={sortBy} num />
        <SortHeader key="trt" label={t("games.trt")} {sort} onsort={sortBy} num />
        <SortHeader key="duration" label={t("games.duration")} {sort} onsort={sortBy} num />
        <th></th>
      </tr>
    </thead>
    <tbody>
      {#each rows as g (g.id)}
        <tr
          class="clickable"
          class:dim={g.hidden}
          class:selected={selection.has(g.id)}
          onclick={() => router.go(`/games/${g.id}`)}
        >
          <td class="sel" onclick={(e) => e.stopPropagation()}>
            <input
              type="checkbox"
              checked={selection.has(g.id)}
              onchange={() => toggleRow(g)}
              aria-label={`${t("bulk.select_row")}: ${label(g)}`}
            />
          </td>
          <td class="card-sub" data-label={t("games.started")}>
            <a href={`#/games/${g.id}`} onclick={(e) => e.stopPropagation()}>{dateTime(g.started_at, i18n.locale)}</a>
          </td>
          <td class="card-title" data-label={t("games.player")}>
            {#if g.player_nickname}{g.player_nickname}
            {:else}<span class="badge warn">{t("games.unassigned")}</span>
              {#if g.card_name}<span class="muted small">„{g.card_name}“</span>{/if}
            {/if}
          </td>
          <td data-label={t("games.station")}>{g.station_id ?? "–"}</td>
          <td class="num card-score" data-label={t("games.score")}><strong>{num(g.score ?? g.live?.score, i18n.locale)}</strong></td>
          <td class="num" data-label={t("games.lines")}>{num(g.lines ?? g.live?.lines, i18n.locale)}</td>
          <td class="num" data-label={t("games.levels")}>{g.start_level ?? "–"} → {g.end_level ?? "–"}</td>
          <td class="num hide-sm" data-label={t("games.trt")}>{pct(g.tetris_rate, i18n.locale)}</td>
          <td class="num hide-sm" data-label={t("games.duration")}>{duration(g.duration_s)}</td>
          <td class="card-badges"><div class="badges">
            {#if g.status !== "finished"}<span class="badge {g.status === 'live' ? 'ok' : ''}">{tDynamic(`games.status.${g.status}`, g.status)}</span>{/if}
            {#if g.cheated}<span class="badge bad">{t("games.cheat", { n: g.cheated })}</span>{/if}
            {#if g.valid === false}<span class="badge bad">{t("games.invalid")}</span>{/if}
            {#if g.is_edited}<span class="badge accent">{t("games.edited")}</span>{/if}
            {#if g.source === "manual"}<span class="badge">{t("games.manual")}</span>{/if}
            {#if g.source === "self_reported"}<span class="badge warn">{t("games.self_reported")}</span>{/if}
            {#if g.hidden}<span class="badge">{t("games.hidden")}</span>{/if}
            {#if g.is_demo}<span class="badge warn" title={g.demo_reason ?? ""}>{t("games.demo")}</span>{/if}
          </div></td>
        </tr>
      {:else}
        <tr><td colspan="10" class="empty">{page ? t("games.none") : loadError ? "–" : t("common.loading")}</td></tr>
      {/each}
    </tbody>
  </table>
</div>
{#if page}
  <Pager total={page.total} limit={LIMIT} {offset} onchange={(o) => { offset = o; void load(); }} />
{/if}

<BulkBar count={selection.size} onclear={() => selection.clear()}>
  {#if page?.event && session.isAdmin}
    <button disabled={bulkBusy} onclick={() => bulk("hide")} title={t("bulk.hide_hint", { event: page.event.name })}>{t("bulk.hide")}</button>
    <button disabled={bulkBusy} onclick={() => bulk("unhide")} title={t("bulk.hide_hint", { event: page.event.name })}>{t("bulk.unhide")}</button>
  {/if}
  <button disabled={bulkBusy} onclick={() => (assigning = true)}>{t("bulk.assign")}</button>
  <button disabled={bulkBusy} onclick={() => bulk("unassign")}>{t("bulk.unassign")}</button>
  {#if session.isAdmin}
    <button disabled={bulkBusy} onclick={() => bulk("demo")} title={t("bulk.demo_hint")}>{t("bulk.demo")}</button>
    <button disabled={bulkBusy} onclick={() => bulk("not_demo")} title={t("bulk.not_demo_hint")}>{t("bulk.not_demo")}</button>
    <button class="danger" disabled={bulkBusy} onclick={() => (confirmDelete = true)}>{t("bulk.delete")}</button>
  {/if}
</BulkBar>

{#if confirmDelete}
  <Modal title={t("bulk.delete_games_title", { n: selection.size })} onclose={() => (confirmDelete = false)}>
    <p>{t("bulk.delete_games_text")}</p>
    <ul class="small picked">
      {#each selection.rows.slice(0, 5) as g (g.id)}<li>{label(g)}</li>{/each}
      {#if selection.size > 5}<li class="muted">{t("bulk.and_more", { n: selection.size - 5 })}</li>{/if}
    </ul>
    {#snippet footer()}
      {#if page?.event}
        <button disabled={bulkBusy} onclick={() => { confirmDelete = false; void bulk("hide"); }}>{t("bulk.hide")}</button>
      {/if}
      <span class="spacer"></span>
      <button onclick={() => (confirmDelete = false)}>{t("common.cancel")}</button>
      <button class="danger" disabled={bulkBusy} onclick={() => bulk("delete")}>{t("bulk.delete")}</button>
    {/snippet}
  </Modal>
{/if}

{#if assigning}
  <Modal title={t("bulk.assign_title", { n: selection.size })} onclose={() => (assigning = false)}>
    <PlayerPicker value={assignPlayer} onselect={(p) => (assignPlayer = p.id)} />
    {#snippet footer()}
      <button onclick={() => (assigning = false)}>{t("common.cancel")}</button>
      <button
        class="primary"
        disabled={bulkBusy || assignPlayer === null}
        onclick={() => bulk("assign", { player_id: assignPlayer })}>{t("bulk.assign")}</button
      >
    {/snippet}
  </Modal>
{/if}

<style>
  .new-games {
    width: 100%;
    justify-content: center;
    margin-bottom: 8px;
    border-color: var(--accent);
    color: var(--accent);
  }
  .searchbar {
    margin-bottom: 8px;
  }
  .searchbar input[type="search"] {
    width: min(320px, 100%);
  }
  .filter-toggle {
    display: none;
  }
  .filters {
    margin-bottom: 12px;
  }
  .sort-pick,
  .score-range {
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .sort-dir {
    min-width: 36px;
    justify-content: center;
  }
  .score-range input {
    width: 110px;
  }
  .score-range input[aria-invalid="true"] {
    border-color: var(--bad);
  }
  .badges {
    display: flex;
    gap: 4px;
    flex-wrap: wrap;
  }
  .field-like {
    display: grid;
    gap: 4px;
  }
  tr.dim td {
    opacity: 0.55;
  }
  .picked {
    margin: 0;
    padding-left: 18px;
  }
  @media (max-width: 640px) {
    .head h1 {
      flex-basis: 100%;
      margin-bottom: 4px;
    }
    .searchbar input[type="search"] {
      flex: 1;
      width: auto;
    }
    .filter-toggle {
      display: inline-flex;
      min-height: 40px;
    }
    .filters {
      display: none;
    }
    .filters.open {
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 8px;
    }
    .filters select {
      width: 100%;
      min-width: 0;
    }
    .filters select,
    .filters input,
    .filters .sort-dir {
      min-height: 40px;
    }
    .sort-pick select,
    .score-range input {
      flex: 1;
      width: auto;
      min-width: 0;
    }
  }
</style>
