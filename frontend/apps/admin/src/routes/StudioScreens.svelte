<script lang="ts">
  // Start, break and end screen: texts, countdown, contents, shared logos.
  import { onMount } from "svelte";
  import { api, ApiError, errorDetail } from "../lib/api";
  import { confirmAsync } from "../lib/confirm.svelte";
  import { i18n, t } from "../lib/i18n.svelte";
  import { toasts } from "../lib/toast.svelte";

  const IDS = ["start", "break", "end"] as const;
  type Id = (typeof IDS)[number];
  interface Look {
    title: string;
    subtitle: string;
    lang: "de" | "en";
    background: "dark" | "transparent";
    countdown_label: string;
    countdown_done: string;
    show_highscore: boolean;
    highscore_count: number;
    show_next_match: boolean;
    show_logos: boolean;
    logo_seconds: number;
  }
  type Stored = Look & { ends_at: string | null };
  interface Screens {
    screens: Record<Id, Stored>;
    logos: string[];
  }

  let id = $state<Id>("break");
  let saved = $state.raw<Screens | null>(null);
  let drafts = $state<Record<Id, Look> | null>(null);
  let minutes = $state(10);
  let busy = $state(false);
  let fileInput = $state<HTMLInputElement>();

  function lookOf(stored: Stored): Look {
    const { ends_at: _, ...look } = stored;
    return look;
  }
  const dirty = (which: Id): boolean =>
    !!saved && !!drafts && JSON.stringify(lookOf(saved.screens[which])) !== JSON.stringify(drafts[which]);
  const endsAt = $derived(saved?.screens[id].ends_at ?? null);
  const validMinutes = $derived(minutes >= 1 && minutes <= 1440);

  async function run(fn: () => Promise<Screens>, message?: string): Promise<void> {
    if (busy) return;
    busy = true;
    try {
      saved = await fn();
      if (message) toasts.ok(message);
    } catch (e) {
      toasts.error(e);
    } finally {
      busy = false;
    }
  }
  function save(): void {
    const body = drafts?.[id];
    void run(() => api<Screens>(`/api/screens/${id}`, { method: "PUT", body }), t("common.saved"));
  }
  function countdown(seconds: number | null): void {
    void run(() => api<Screens>(`/api/screens/${id}/countdown`, { method: "POST", body: { seconds } }));
  }
  async function upload(file: File): Promise<Screens> {
    const response = await fetch("/api/screens/logos", { method: "POST", body: file, credentials: "same-origin" });
    const body: unknown = await response.json().catch(() => null);
    if (!response.ok) throw new ApiError(response.status, errorDetail(body, response.statusText));
    return body as Screens;
  }
  async function pickFiles(event: Event): Promise<void> {
    const input = event.currentTarget as HTMLInputElement;
    const files = [...(input.files ?? [])];
    input.value = "";
    for (const file of files) await run(() => upload(file));
  }
  async function removeLogo(name: string): Promise<void> {
    const ok = await confirmAsync({ title: t("screens.confirm_delete_logo"), danger: true, confirmLabel: t("common.delete") });
    if (ok) await run(() => api<Screens>(`/api/screens/logos/${name}`, { method: "DELETE" }));
  }

  onMount(async () => {
    await run(() => api<Screens>("/api/screens"));
    if (saved) {
      const s = saved.screens;
      drafts = { start: lookOf(s.start), break: lookOf(s.break), end: lookOf(s.end) };
    }
  });
</script>

<p><a href="#/studio">← {t("studio.title")}</a></p>
<h1>{t("screens.title")}</h1>
<p class="muted">{t("screens.hint")}</p>

{#if saved && drafts}
  {@const d = drafts[id]}
  <div class="row tabs" role="tablist">
    {#each IDS as which (which)}
      <button role="tab" aria-selected={id === which} class:primary={id === which} onclick={() => (id = which)}>
        {t(`screens.${which}`)}{dirty(which) ? " •" : ""}
      </button>
    {/each}
    <code class="mono muted">/screen/{id}</code>
  </div>
  <div class="cols">
    <div class="preview">
      {#key id}<iframe src={`/screen/${id}`} title={t(`screens.${id}`)}></iframe>{/key}
    </div>
    <div class="form">
      <section class="panel">
        <h2>{t("screens.countdown")}</h2>
        <div class="row">
          <label class="field">{t("screens.minutes")}<input type="number" min="1" max="1440" bind:value={minutes} /></label>
          <button class="primary" disabled={busy || !validMinutes} onclick={() => countdown(Math.round(minutes * 60))}>{t("screens.start_countdown")}</button>
          <button disabled={busy || endsAt === null} onclick={() => countdown(null)}>{t("screens.stop_countdown")}</button>
        </div>
        {#if endsAt}
          <p class="muted small">{t("screens.ends_at", { time: new Date(endsAt).toLocaleTimeString(i18n.locale) })}</p>
        {/if}
        <label class="field">{t("screens.countdown_label")}<input maxlength="60" bind:value={d.countdown_label} /></label>
        <label class="field">{t("screens.countdown_done")}<input maxlength="60" bind:value={d.countdown_done} /></label>
      </section>
      <section class="panel">
        <h2>{t("screens.text")}</h2>
        <label class="field">{t("screens.field_title")}<input maxlength="60" bind:value={d.title} /></label>
        <label class="field">{t("screens.field_subtitle")}<input maxlength="160" bind:value={d.subtitle} /></label>
        <label class="field">
          {t("screens.lang")}
          <select bind:value={d.lang}><option value="de">Deutsch</option><option value="en">English</option></select>
        </label>
        <label class="field">
          {t("screens.background")}
          <select bind:value={d.background}>
            <option value="dark">{t("screens.bg_dark")}</option>
            <option value="transparent">{t("screens.bg_transparent")}</option>
          </select>
        </label>
      </section>
      <section class="panel">
        <h2>{t("screens.blocks")}</h2>
        <div class="row">
          <label class="check"><input type="checkbox" bind:checked={d.show_highscore} /> {t("screens.show_highscore")}</label>
          <span class="spacer"></span>
          <label class="field">{t("screens.highscore_count")}<input type="number" min="3" max="10" bind:value={d.highscore_count} disabled={!d.show_highscore} /></label>
        </div>
        <label class="check"><input type="checkbox" bind:checked={d.show_next_match} /> {t("screens.show_next_match")}</label>
        <div class="row">
          <label class="check"><input type="checkbox" bind:checked={d.show_logos} /> {t("screens.show_logos")}</label>
          <span class="spacer"></span>
          <label class="field">{t("screens.logo_seconds")}<input type="number" min="3" max="120" bind:value={d.logo_seconds} disabled={!d.show_logos} /></label>
        </div>
      </section>
      <button class="primary save" disabled={busy || !dirty(id)} onclick={save}>{t("common.save")}</button>
    </div>
  </div>

  <section class="panel logos">
    <div class="row">
      <h2>{t("screens.show_logos")}</h2>
      <span class="spacer"></span>
      <input bind:this={fileInput} type="file" accept="image/png,image/jpeg,image/webp" multiple hidden onchange={pickFiles} />
      <button disabled={busy} onclick={() => fileInput?.click()}>+ {t("screens.add_logo")}</button>
    </div>
    <p class="muted small">{t("screens.logos_hint")}</p>
    <div class="row">
      {#each saved.logos as name (name)}
        <figure>
          <img src={`/screen-logos/${name}`} alt="" />
          <button class="danger" disabled={busy} onclick={() => removeLogo(name)}>{t("common.delete")}</button>
        </figure>
      {:else}
        <p class="muted small">{t("screens.no_logos")}</p>
      {/each}
    </div>
  </section>
{:else}
  <p class="muted">{t("common.loading")}</p>
{/if}

<style>
  .tabs {
    margin-bottom: 12px;
  }
  .cols {
    display: grid;
    gap: 14px;
    grid-template-columns: minmax(0, 3fr) minmax(300px, 2fr);
    align-items: start;
  }
  @media (max-width: 1000px) {
    .cols {
      grid-template-columns: minmax(0, 1fr);
    }
  }
  .preview iframe {
    width: 100%;
    aspect-ratio: 16 / 9;
    border: 1px solid var(--line);
    border-radius: 8px;
  }
  .form,
  .form .panel {
    display: grid;
    gap: 10px;
  }
  .form h2,
  .logos h2 {
    margin: 0;
  }
  .save {
    justify-content: center;
  }
  input[type="number"] {
    width: 90px;
  }
  .logos {
    margin-top: 14px;
  }
  figure {
    margin: 0;
    display: grid;
    gap: 6px;
    justify-items: center;
  }
  figure img {
    width: 160px;
    height: 90px;
    object-fit: contain;
    background: #000;
    border-radius: 6px;
  }
</style>
