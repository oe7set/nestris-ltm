<script lang="ts">
  // The NestrisLTM dock inside OBS (opened by the plugin obs-nestrisltm,
  // /obs/dock). One narrow column: hearts of the scene on air, switch OBS
  // scenes, rounds, add a source, set OBS up.
  import { onMount } from "svelte";
  import HeartsPanel from "../components/obs/HeartsPanel.svelte";
  import RoundPanel from "../components/obs/RoundPanel.svelte";
  import SetupPanel from "../components/obs/SetupPanel.svelte";
  import { api } from "../lib/api";
  import { i18n, t } from "../lib/i18n.svelte";
  import {
    liveSlugs,
    needsSetup,
    type CatalogItem,
    type MatchOption,
    type ObsScene,
    type ObsState,
    type SceneState,
  } from "../lib/obs";
  import { ErrorOnce, poll } from "../lib/poll";
  import type { LayoutInfo, SceneRow } from "../lib/studio";
  import { toasts } from "../lib/toast.svelte";

  let obs = $state<ObsState | null>(null);
  let loaded = $state(false);
  let catalog = $state<CatalogItem[]>([]);
  let scenes = $state<SceneRow[]>([]);
  let layouts = $state<LayoutInfo[]>([]);
  let live = $state<Record<string, SceneState>>({});
  let matches = $state<MatchOption[]>([]);
  let setup = $state(false);
  let busy = $state(false);
  const errors = new ErrorOnce();

  async function pollObs(): Promise<void> {
    try {
      obs = (await api<{ state: ObsState | null }>("/api/obs/state")).state;
      loaded = true;
      errors.ok();
    } catch (e) {
      errors.report(e);
    }
  }
  async function pollHearts(): Promise<void> {
    live = await api<Record<string, SceneState>>("/api/scenes/states");
    // An error here means there is no active event: simply no matches.
    matches = await api<{ matches: MatchOption[] }>("/api/tournament/matches").then(
      (r) => r.matches,
      () => [],
    );
  }
  async function pollLists(): Promise<void> {
    [scenes, layouts, catalog] = await Promise.all([
      api<SceneRow[]>("/api/scenes"),
      api<LayoutInfo[]>("/api/scenes/layouts"),
      api<CatalogItem[]>("/api/obs/catalog"),
    ]);
  }

  async function send(path: string, body: unknown, message?: string): Promise<void> {
    if (busy) return;
    busy = true;
    try {
      await api(`/api/obs/${path}`, { method: "POST", body });
      if (message) toasts.ok(message);
    } catch (e) {
      toasts.error(e);
    } finally {
      busy = false;
      await pollObs();
    }
  }
  const show = (s: ObsScene): void => void send("switch", { uuid: s.uuid });
  const title = (c: CatalogItem): string => (i18n.locale === "en" ? c.title_en : c.title_de);

  // Hearts follow the scene on air; a manual choice holds until that changes.
  const onAir = $derived(liveSlugs(obs)[0] ?? null);
  let picked = $state<{ slug: string; during: string | null } | null>(null);
  const chosen = $derived(picked && picked.during === onAir ? picked.slug : onAir);
  const pairsOf = (s: SceneRow): number => layouts.find((l) => l.id === s.layout)?.pairs.length ?? 0;
  const scene = $derived(scenes.find((s) => s.slug === chosen) ?? scenes.find((s) => pairsOf(s) > 0) ?? scenes[0]);
  const layout = $derived(layouts.find((l) => l.id === scene?.layout));

  onMount(() => {
    void pollObs();
    void pollHearts().catch((e) => toasts.error(e));
    void pollLists().catch((e) => toasts.error(e));
    const stops = [poll(pollObs, 500), poll(pollHearts, 1000), poll(pollLists, 5000)];
    return () => stops.forEach((stop) => stop());
  });
</script>

<main class="dock">
  {#if !loaded}
    <p class="muted">{t("common.loading")}</p>
  {:else if !obs}
    <p class="muted">{t("obs.not_connected")}</p>
  {:else}
    {#if setup}
      <section class="panel">
        <h2>{t("obs.setup")}</h2>
        <SetupPanel ondone={() => { setup = false; void pollObs(); }} />
      </section>
    {:else if needsSetup(obs)}
      <section class="panel first">
        <p>{t("obs.first_run")}</p>
        <button class="primary" onclick={() => (setup = true)}>{t("obs.setup")}</button>
      </section>
    {/if}

    {#if scene}
      <section class="panel">
        <div class="row pick">
          <h2>{t("obs.hearts")}</h2>
          <select
            aria-label={t("obs.hearts_scene")}
            value={scene.slug}
            onchange={(e) => (picked = { slug: e.currentTarget.value, during: onAir })}
          >
            {#each scenes as s (s.slug)}<option value={s.slug}>{s.name}{s.slug === onAir ? " · LIVE" : ""}</option>{/each}
          </select>
        </div>
        <HeartsPanel {scene} {layout} live={live[scene.slug]} {matches} refresh={pollHearts} />
      </section>
    {/if}

    <section class="panel">
      <h2>{t("obs.scenes")}</h2>
      {#if obs.studio_mode}<p class="muted small">{t("obs.studio_mode")}</p>{/if}
      <div class="scenes">
        {#each obs.scenes as s (s.uuid)}
          {@const isLive = s.uuid === obs.program}
          <button
            class="scene"
            class:live={isLive}
            class:preview={obs.studio_mode && s.uuid === obs.preview}
            aria-pressed={isLive}
            disabled={busy}
            onclick={() => show(s)}
          >
            <span>{s.name}</span>
            {#if isLive}<span class="tag">LIVE</span>{/if}
          </button>
        {/each}
      </div>
    </section>

    {#if scene}
      <RoundPanel {scene} {layout} live={live[scene.slug]} />
    {/if}

    <section class="panel">
      <details>
        <summary>{t("obs.sources")}</summary>
        <p class="muted small">{t("obs.sources_hint")}</p>
        <ul>
          {#each catalog as c (c.id)}
            <li>
              <span>{title(c)}</span>
              <button
                aria-label={t("obs.add", { name: title(c) })}
                disabled={busy}
                onclick={() => send("add-source", { item: c.id }, t("obs.added", { name: title(c) }))}>+</button
              >
            </li>
          {/each}
        </ul>
      </details>
    </section>
    {#if !setup && !needsSetup(obs)}
      <button class="setup" onclick={() => (setup = true)}>⚙ {t("obs.setup")}</button>
    {/if}
  {/if}
</main>

<style>
  .dock {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 8px;
    padding: 8px;
    align-content: start;
  }
  .dock :global(.panel) {
    padding: 10px;
    min-width: 0;
  }
  .first {
    border-color: var(--accent);
  }
  .first p {
    margin-top: 0;
  }
  h2 {
    margin: 0 0 8px;
    font-size: 13px;
  }
  .pick {
    margin-bottom: 8px;
  }
  .pick h2 {
    margin: 0;
  }
  .pick select {
    flex: 1 1 120px;
    min-width: 0;
  }
  .scenes {
    display: grid;
    gap: 6px;
    grid-template-columns: repeat(auto-fill, minmax(100px, 1fr));
  }
  .scene {
    min-height: 40px;
    justify-content: space-between;
    text-align: left;
    overflow-wrap: anywhere;
    line-height: 1.2;
    padding: 6px 8px;
  }
  .scene.preview {
    border-color: var(--ok);
  }
  .scene.live {
    border-color: var(--bad);
    background: #4a1218;
  }
  .tag {
    background: var(--bad);
    color: #fff;
    font-size: 10px;
    font-weight: 700;
    white-space: nowrap;
    border-radius: 4px;
    padding: 1px 4px;
  }
  .dock :global(summary) {
    cursor: pointer;
    color: var(--muted);
    font-weight: 600;
  }
  .dock :global(details[open] > summary) {
    margin-bottom: 8px;
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 4px;
  }
  li {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
  }
  .setup {
    justify-self: start;
  }
</style>
