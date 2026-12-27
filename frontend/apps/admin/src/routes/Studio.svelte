<script lang="ts">
  // Scene studio, overview: every scene with a live thumbnail and its OBS
  // address. Scenes with players against each other form a block with their
  // player views (one player full screen, following the main scene). "New
  // scene" goes step by step (CreateScene). Own layouts without a scene,
  // import and export are one level down.
  import { onMount } from "svelte";
  import Modal from "../components/Modal.svelte";
  import CreateScene from "../components/studio/CreateScene.svelte";
  import SceneUrlDialog from "../components/studio/SceneUrlDialog.svelte";
  import TemplatePicker from "../components/studio/TemplatePicker.svelte";
  import Thumb from "../components/Thumb.svelte";
  import { api, ApiError } from "../lib/api";
  import { copyText } from "../lib/clipboard";
  import { confirmAsync } from "../lib/confirm.svelte";
  import { i18n, t, tDynamic } from "../lib/i18n.svelte";
  import { router } from "../lib/router.svelte";
  import {
    downloadExport,
    readImportFile,
    groupScenes,
    partnerOf,
    type CustomLayout,
    type LayoutChoice,
    type LayoutInfo,
    type SceneRow,
    type Template,
  } from "../lib/studio";
  import { toasts } from "../lib/toast.svelte";
  import type { StationRow } from "../lib/types";

  let scenes = $state<SceneRow[]>([]);
  let layouts = $state<LayoutInfo[]>([]);
  let customs = $state<CustomLayout[]>([]);
  let templates = $state.raw<Template[]>([]);
  let stations = $state.raw<StationRow[]>([]);
  let selected = $state<Set<number>>(new Set());
  let loading = $state(true);
  let headMenu = $state(false);
  let cardMenu = $state<number | null>(null);
  let showLayouts = $state(false);

  let creating = $state(false);
  let addressing = $state.raw<SceneRow | null>(null);
  // Player views for every player of a scene
  let viewsFor = $state<SceneRow | null>(null);
  let viewTemplate = $state.raw<LayoutChoice | null>(null);
  let busy = $state(false);

  // Import dialog
  interface ImportItem {
    slug?: string;
    id?: string;
    name: string;
    status: "new" | "conflict" | "same";
    errors: string[];
    existing_name?: string;
    suggested_slug?: string;
    layout?: string;
  }
  let importFile = $state<unknown>(null);
  let importReport = $state<{ ok: boolean; scenes: ImportItem[]; layouts: ImportItem[] } | null>(null);
  let sceneDecisions = $state<Record<string, string>>({});
  let layoutDecisions = $state<Record<string, string>>({});
  let importing = $state(false);
  let fileInput: HTMLInputElement;

  async function load(): Promise<void> {
    try {
      [scenes, layouts, customs, templates, stations] = await Promise.all([
        api<SceneRow[]>("/api/scenes"),
        api<LayoutInfo[]>("/api/scenes/layouts"),
        api<CustomLayout[]>("/api/overlay-layouts"),
        api<Template[]>("/api/studio/templates"),
        api<StationRow[]>("/api/stations"),
      ]);
    } catch (e) {
      toasts.error(e);
    } finally {
      loading = false;
    }
  }

  function layoutTitle(key: string): string {
    const own = customs.find((c) => c.key === key);
    if (own) {
      // An adapted scene: name the template it came from.
      const tpl = templates.find((x) => x.id === own.template_id);
      if (!tpl) return own.name;
      return t("studio.adapted_from", { name: i18n.locale === "en" ? tpl.name_en : tpl.name_de });
    }
    const l = layouts.find((x) => x.id === key);
    if (!l) return key;
    return i18n.locale === "en" ? l.title_en : l.title_de;
  }

  const isCustom = (key: string): boolean => key.startsWith("custom:");

  // ---- scenes

  const pairsOf = (s: SceneRow): [number, number][] => layouts.find((l) => l.id === s.layout)?.pairs ?? [];
  const groups = $derived(groupScenes(scenes));
  // Players against each other: a block of its own with the player views.
  const blocks = $derived(groups.filter((g) => g.views.length || (pairsOf(g.main).length && g.main.source_scene_id === null)));
  const singles = $derived(groups.filter((g) => !blocks.includes(g)));
  const mains = $derived(blocks.map((g) => g.main));
  const missing = (main: SceneRow, views: SceneRow[]): number =>
    pairsOf(main).flat().filter((slot) => !views.some((v) => v.source_slot === slot)).length;

  function stationOf(s: SceneRow, slot: number | null): string {
    const id = s.slots.find((x) => x.slot === slot)?.station_id;
    return id ? (stations.find((x) => x.id === id)?.name ?? id) : t("studio.no_station");
  }
  function viewInfo(main: SceneRow, view: SceneRow): string {
    const slot = view.source_slot ?? 0;
    return t("studio.player_at", {
      n: slot + 1,
      station: stationOf(main, slot),
      opponent: stationOf(main, partnerOf(pairsOf(main), slot)),
    });
  }

  function openViews(main: SceneRow): void {
    const views = templates.filter((tpl) => tpl.perspective === "player" && tpl.side === "left");
    const first = views.find((tpl) => tpl.featured) ?? views[0];
    viewTemplate = first ? { kind: "template", template: first } : null;
    viewsFor = main;
  }

  async function createViews(): Promise<void> {
    if (!viewsFor || viewTemplate?.kind !== "template" || busy) return;
    busy = true;
    try {
      const r = await api<{ created: unknown[] }>(`/api/scenes/${viewsFor.id}/player-scenes`, {
        method: "POST",
        body: { template: viewTemplate.template.id },
      });
      toasts.ok(t("studio.views_created", { n: r.created.length }));
      viewsFor = null;
      await load();
    } catch (e) {
      toasts.error(e);
    } finally {
      busy = false;
    }
  }

  async function duplicate(scene: SceneRow): Promise<void> {
    cardMenu = null;
    try {
      const copy = await api<SceneRow>(`/api/scenes/${scene.id}/duplicate`, { method: "POST", body: {} });
      toasts.ok(t("studio.duplicated", { name: copy.name }));
      await load();
    } catch (e) {
      toasts.error(e);
    }
  }

  async function remove(scene: SceneRow): Promise<void> {
    cardMenu = null;
    const followers = scenes.filter((s) => s.source_scene_id === scene.id);
    const text = followers.length ? t("studio.delete_main_warning", { scenes: followers.map((s) => s.name).join(", ") }) : undefined;
    if (!(await confirmAsync({ title: t("studio.confirm_delete_scene", { name: scene.name }), text, danger: true, confirmLabel: t("common.delete") }))) return;
    try {
      await api(`/api/scenes/${scene.id}`, { method: "DELETE" });
      // Its own layout goes too when no other scene uses it.
      const own = customs.find((c) => c.key === scene.layout);
      if (own && (own.used_by ?? []).every((slug) => slug === scene.slug)) {
        await api(`/api/overlay-layouts/${own.id}`, { method: "DELETE" }).catch(() => {});
      }
      const next = new Set(selected);
      next.delete(scene.id);
      selected = next;
      await load();
    } catch (e) {
      toasts.error(e);
    }
  }

  function toggle(id: number): void {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    selected = next;
  }

  async function exportScenes(ids: number[] | null): Promise<void> {
    headMenu = false;
    cardMenu = null;
    try {
      await downloadExport(ids ? { scenes: ids.join(",") } : {});
    } catch (e) {
      toasts.error(e);
    }
  }

  async function copyUrl(scene: SceneRow): Promise<void> {
    try {
      await copyText(`${location.origin}/o/${scene.slug}`);
      toasts.ok(t("studio.url_copied"));
    } catch (e) {
      toasts.error(e);
    }
  }

  // ---- own layouts

  async function duplicateLayout(l: CustomLayout): Promise<void> {
    try {
      await api(`/api/overlay-layouts/${l.id}/duplicate`, { method: "POST", body: {} });
      await load();
    } catch (e) {
      toasts.error(e);
    }
  }

  async function removeLayout(l: CustomLayout): Promise<void> {
    if (!(await confirmAsync({ title: t("studio.confirm_delete_layout", { name: l.name }), danger: true, confirmLabel: t("common.delete") }))) return;
    try {
      await api(`/api/overlay-layouts/${l.id}`, { method: "DELETE" });
      await load();
    } catch (e) {
      toasts.error(e);
    }
  }

  // ---- import

  async function pickFile(event: Event): Promise<void> {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = "";
    if (!file) return;
    try {
      importFile = await readImportFile(file);
      importReport = await api("/api/studio/import", { method: "POST", body: { file: importFile, dry_run: true } });
      sceneDecisions = Object.fromEntries(
        importReport!.scenes.map((s) => [s.slug!, s.status === "new" ? "create" : "rename"]),
      );
      layoutDecisions = Object.fromEntries(
        importReport!.layouts.map((l) => [l.id!, l.status === "new" ? "create" : l.status === "same" ? "keep" : "copy"]),
      );
    } catch (e) {
      importFile = null;
      importReport = null;
      toasts.error(e instanceof ApiError || e instanceof Error ? e : String(e));
    }
  }

  async function runImport(): Promise<void> {
    importing = true;
    try {
      const result = await api<{ imported: { scenes: string[]; layouts: string[] } }>("/api/studio/import", {
        method: "POST",
        body: { file: importFile, dry_run: false, scenes: sceneDecisions, layouts: layoutDecisions },
      });
      toasts.ok(t("studio.imported", { scenes: result.imported.scenes.length, layouts: result.imported.layouts.length }));
      importReport = null;
      importFile = null;
      await load();
    } catch (e) {
      toasts.error(e);
    } finally {
      importing = false;
    }
  }

  const sceneOptions: Record<string, string[]> = { new: ["create", "skip"], conflict: ["rename", "overwrite", "skip"] };
  const layoutOptions: Record<string, string[]> = {
    new: ["create", "skip"],
    same: ["keep", "copy", "skip"],
    conflict: ["keep", "replace", "copy", "skip"],
  };

  // Own layouts that no scene uses (the rest live in their scene).
  const loose = $derived(customs.filter((c) => !(c.used_by ?? []).length));
  const fixed = $derived(layouts.filter((l) => !l.custom && l.id !== "replay"));

  onMount(() => {
    void load();
    const close = (e: MouseEvent): void => {
      if (!(e.target as Element | null)?.closest(".menu")) {
        headMenu = false;
        cardMenu = null;
      }
    };
    addEventListener("click", close);
    return () => removeEventListener("click", close);
  });
</script>

{#snippet card(s: SceneRow, info: string)}
  <article class="card panel" class:sel={selected.has(s.id)}>
    <a class="thumb-link" href="#/studio/scene/{s.id}" aria-label={s.name}>
      <Thumb slug={s.slug} title={s.name} />
    </a>
    <div class="row meta">
      <label class="check" title={t("studio.select_export")}><input type="checkbox" checked={selected.has(s.id)} onchange={() => toggle(s.id)} /></label>
      <div class="grow">
        <strong>{s.name}</strong>
        <div class="muted info ellipsis" title={info}>{info}</div>
      </div>
      <span class="badge {isCustom(s.layout) ? 'accent' : ''}" title={isCustom(s.layout) ? t("studio.badge_custom_hint") : t("studio.badge_fixed_hint")}>
        {isCustom(s.layout) ? t("studio.badge_custom") : t("studio.badge_fixed")}
      </span>
      {#if s.flow === "quali"}<span class="badge ok">{t("studio.quali_badge")}</span>{/if}
    </div>
    <div class="row url">
      <code class="mono">/o/{s.slug}</code>
      <button class="small" title={t("studio.obs_hint")} onclick={() => copyUrl(s)}>{t("studio.copy_url")}</button>
    </div>
    <div class="row actions">
      <a class="button primary" href="#/studio/scene/{s.id}">{t("studio.open_editor")}</a>
      <span class="spacer"></span>
      <div class="menu">
        <button aria-haspopup="menu" aria-expanded={cardMenu === s.id} aria-label={t("studio.more")} onclick={() => (cardMenu = cardMenu === s.id ? null : s.id)}>⋯</button>
        {#if cardMenu === s.id}
          <div class="menu-list" role="menu">
            <button role="menuitem" onclick={() => (addressing = s)}>{t("studio.change_url")}</button>
            <button role="menuitem" onclick={() => duplicate(s)}>{t("studio.duplicate")}</button>
            <button role="menuitem" onclick={() => exportScenes([s.id])}>{t("studio.export")}</button>
            <a role="menuitem" href="/o/{s.slug}" target="_blank" rel="noopener">{t("studio.open_overlay")} ↗</a>
            <button role="menuitem" class="danger-text" onclick={() => remove(s)}>{t("common.delete")}</button>
          </div>
        {/if}
      </div>
    </div>
  </article>
{/snippet}

<div class="head row">
  <h1>{t("studio.title")}</h1>
  <span class="spacer"></span>
  <a class="button" href="#/studio/screens">{t("screens.title")}</a>
  <div class="menu">
    <button aria-haspopup="menu" aria-expanded={headMenu} onclick={() => (headMenu = !headMenu)}>{t("studio.more")} ▾</button>
    {#if headMenu}
      <div class="menu-list" role="menu">
        <button role="menuitem" onclick={() => { headMenu = false; fileInput.click(); }}>{t("studio.import")}</button>
        <button role="menuitem" disabled={!scenes.length} onclick={() => exportScenes(selected.size ? [...selected] : null)}>
          {selected.size ? t("studio.export_selected", { n: selected.size }) : t("studio.export_all")}
        </button>
        <button role="menuitem" onclick={() => { headMenu = false; router.go("/studio/layout/new"); }}>{t("studio.new_layout")}</button>
      </div>
    {/if}
  </div>
  <input bind:this={fileInput} type="file" accept=".json,application/json" hidden onchange={pickFile} />
  <button class="primary" onclick={() => (creating = true)}>+ {t("studio.new_scene")}</button>
</div>
<p class="hint">{t("studio.hint")}</p>

{#if loading}
  <p class="muted">{t("common.loading")}</p>
{:else}
  {#if scenes.length === 0}
    <div class="panel empty">
      <p>{t("studio.no_scenes")}</p>
      <button class="primary" onclick={() => (creating = true)}>+ {t("studio.new_scene")}</button>
    </div>
  {/if}
  {#each blocks as g (g.main.id)}
    {@const left = missing(g.main, g.views)}
    <section class="block" aria-label={g.main.name}>
      <div class="main">{@render card(g.main, layoutTitle(g.main.layout))}</div>
      <div class="views">
        <div class="row views-head">
          <h2>{t("studio.views")}</h2>
          <span class="spacer"></span>
          {#if left}
            <button class:primary={!g.views.length} onclick={() => openViews(g.main)}>{g.views.length ? t("studio.views_rest", { n: left }) : t("studio.views_all")}</button>
          {/if}
        </div>
        {#if g.views.length}
          <div class="gallery view-cards">
            {#each g.views as v (v.id)}{@render card(v, viewInfo(g.main, v))}{/each}
          </div>
        {:else}
          <p class="muted">{t("studio.views_hint")}</p>
        {/if}
      </div>
    </section>
  {/each}

  {#if singles.length}
    {#if blocks.length}<h2 class="other">{t("studio.other_scenes")}</h2>{/if}
    <div class="gallery">
      {#each singles as g (g.main.id)}{@render card(g.main, layoutTitle(g.main.layout))}{/each}
    </div>
  {/if}

  <section class="own">
    <button class="link toggle" aria-expanded={showLayouts} onclick={() => (showLayouts = !showLayouts)}>
      {showLayouts ? "▾" : "▸"} {t("studio.loose_layouts")} ({loose.length})
    </button>
    {#if showLayouts}
      <p class="muted small">{t("studio.loose_hint")}</p>
      <div class="gallery small-cards">
        {#each loose as l (l.id)}
          <article class="card panel">
            <div class="row meta">
              <div class="grow">
                <strong>{l.name}</strong>
                <div class="muted small">{t("studio.slots", { n: l.slots ?? "?" })}{l.pairs.length ? ` · ${t("studio.pairs", { n: l.pairs.length })}` : ""}</div>
              </div>
              {#if !l.valid}<span class="badge bad">{t("studio.invalid")}</span>{/if}
            </div>
            <div class="row actions">
              <a class="button primary" href="#/studio/layout/{l.id}">{t("common.edit")}</a>
              <button onclick={() => duplicateLayout(l)}>{t("studio.duplicate")}</button>
              <span class="spacer"></span>
              <button class="danger" onclick={() => removeLayout(l)}>{t("common.delete")}</button>
            </div>
          </article>
        {:else}
          <p class="muted small">{t("studio.no_layouts")}</p>
        {/each}
      </div>
    {/if}
  </section>
{/if}

{#if addressing}
  {@const id = addressing.id}
  <SceneUrlDialog
    scene={addressing}
    {scenes}
    onclose={() => (addressing = null)}
    onchanged={(change) => (scenes = scenes.map((s) => (s.id === id ? { ...s, ...change } : s)))}
  />
{/if}

{#if creating}
  <CreateScene
    {templates}
    builtins={fixed}
    {layouts}
    {mains}
    {scenes}
    {stations}
    onclose={() => (creating = false)}
    oncreated={(scene) => { creating = false; router.go(`/studio/scene/${scene.id}`); }}
  />
{/if}

{#if viewsFor}
  <Modal title={t("studio.views_title", { name: viewsFor.name })} onclose={() => (viewsFor = null)} wide>
    <p class="muted small">{t("studio.views_explain")}</p>
    <TemplatePicker {templates} selected={viewTemplate} kind="view" bothSides onpick={(c) => (viewTemplate = c)} />
    {#snippet footer()}
      <button onclick={() => (viewsFor = null)}>{t("common.cancel")}</button>
      <button class="primary" disabled={busy || !viewTemplate} onclick={createViews}>
        {t("studio.views_create", { n: viewsFor ? missing(viewsFor, scenes.filter((v) => v.source_scene_id === viewsFor?.id)) : 0 })}
      </button>
    {/snippet}
  </Modal>
{/if}

{#if importReport}
  <Modal title={t("studio.import_title")} onclose={() => (importReport = null)} wide>
    {#if !importReport.ok}<p class="error-box">{t("studio.import_errors")}</p>{/if}
    {#if importReport.layouts.length}
      <h3>{t("studio.tab_layouts")}</h3>
      <table>
        <tbody>
          {#each importReport.layouts as l (l.id)}
            <tr>
              <td><strong>{l.name}</strong></td>
              <td><span class="badge {l.status === 'conflict' ? 'warn' : l.status === 'new' ? 'ok' : ''}">{t(`studio.status_${l.status}`)}</span>
                {#if l.existing_name}<span class="muted small"> ({l.existing_name})</span>{/if}</td>
              <td>
                {#if l.errors.length}
                  <span class="bad-text small">{l.errors.join("; ")}</span>
                {:else}
                  <select bind:value={layoutDecisions[l.id!]}>
                    {#each layoutOptions[l.status] ?? [] as o (o)}<option value={o}>{tDynamic(`studio.decision_${o}`, o)}</option>{/each}
                  </select>
                {/if}
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    {/if}
    <h3>{t("studio.tab_scenes")}</h3>
    <table>
      <tbody>
        {#each importReport.scenes as s (s.slug)}
          <tr>
            <td><strong>{s.name}</strong><div class="muted small">/o/{s.slug} · {layoutTitle(s.layout ?? "")}</div></td>
            <td><span class="badge {s.status === 'conflict' ? 'warn' : 'ok'}">{t(`studio.status_${s.status}`)}</span></td>
            <td>
              {#if s.errors.length}
                <span class="bad-text small">{s.errors.join("; ")}</span>
              {:else}
                <select bind:value={sceneDecisions[s.slug!]}>
                  {#each sceneOptions[s.status] ?? [] as o (o)}
                    <option value={o}>{o === "rename" ? t("studio.decision_rename", { slug: s.suggested_slug ?? "" }) : tDynamic(`studio.decision_${o}`, o)}</option>
                  {/each}
                </select>
              {/if}
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
    <p class="muted small">{t("studio.import_note")}</p>
    {#snippet footer()}
      <button onclick={() => (importReport = null)}>{t("common.cancel")}</button>
      <button class="primary" disabled={!importReport?.ok || importing} onclick={runImport}>{t("studio.import_run")}</button>
    {/snippet}
  </Modal>
{/if}

<style>
  .head {
    gap: 10px;
    margin-bottom: 4px;
  }
  .head h1 {
    margin: 0;
  }
  .empty {
    display: grid;
    gap: 10px;
    justify-items: start;
    margin-bottom: 14px;
  }
  .gallery {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
    gap: 14px;
  }
  .block {
    display: grid;
    grid-template-columns: minmax(300px, 400px) minmax(0, 1fr);
    gap: 16px;
    padding: 14px;
    margin-bottom: 16px;
    border: 1px solid var(--line);
    border-radius: 12px;
  }
  .views {
    display: grid;
    gap: 10px;
    align-content: start;
  }
  .views-head h2,
  .other {
    margin: 0;
    font-size: 15px;
  }
  .other {
    margin: 22px 0 10px;
  }
  /* Who a view shows is the point of its card: never cut off. */
  .view-cards :global(.ellipsis) {
    white-space: normal;
  }
  .view-cards {
    grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  }
  @media (max-width: 1000px) {
    .block {
      grid-template-columns: 1fr;
    }
  }
  .small-cards {
    grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  }
  .card {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    min-width: 0;
    gap: 8px;
    align-content: start;
  }
  .card.sel {
    border-color: var(--accent);
  }
  .thumb-link {
    display: block;
  }
  .meta {
    gap: 10px;
    align-items: center;
  }
  .grow {
    flex: 1;
    min-width: 0;
  }
  .info {
    font-size: 13px;
  }
  .ellipsis {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .url {
    gap: 8px;
    align-items: center;
  }
  .url code {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .small {
    padding: 2px 8px;
    font-size: 13px;
  }
  .actions {
    gap: 6px;
    flex-wrap: wrap;
  }
  .menu {
    position: relative;
  }
  .menu-list {
    position: absolute;
    right: 0;
    top: calc(100% + 4px);
    z-index: 20;
    display: grid;
    min-width: 220px;
    padding: 4px;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 8px;
    box-shadow: 0 8px 24px rgb(0 0 0 / 0.4);
  }
  .menu-list button,
  .menu-list a {
    text-align: left;
    border: 0;
    background: none;
    padding: 8px 10px;
    color: inherit;
    border-radius: 6px;
  }
  .menu-list button:hover,
  .menu-list a:hover {
    background: var(--panel-2);
  }
  .danger-text {
    color: var(--bad, #f83800) !important;
  }
  .own {
    margin-top: 28px;
    display: grid;
    gap: 8px;
  }
  .toggle {
    justify-self: start;
    font-size: 15px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin-bottom: 12px;
  }
  td {
    padding: 6px 8px;
    border-bottom: 1px solid var(--line);
    vertical-align: top;
  }
  .bad-text {
    color: var(--bad);
  }
</style>
