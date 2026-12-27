<script lang="ts">
  // New scene in three steps: what it shows, which template, who plays.
  import { untrack } from "svelte";
  import { api } from "../../lib/api";
  import { i18n, t, tDynamic } from "../../lib/i18n.svelte";
  import {
    isSlug,
    kindOf,
    sideOf,
    slugify,
    TEMPLATE_KINDS,
    withoutSide,
    type LayoutChoice,
    type LayoutInfo,
    type SceneRow,
    type Template,
    type TemplateKind,
  } from "../../lib/studio";
  import { toasts } from "../../lib/toast.svelte";
  import type { StationRow } from "../../lib/types";
  import Modal from "../Modal.svelte";
  import Thumb from "../Thumb.svelte";
  import { definitionPreview } from "../../lib/studio";
  import SourceFields from "./SourceFields.svelte";
  import TemplatePicker from "./TemplatePicker.svelte";

  interface Props {
    templates: Template[];
    /** Fixed built-in layouts (without the replay). */
    builtins: LayoutInfo[];
    layouts: LayoutInfo[];
    /** Scenes with pairs that are no player views themselves. */
    mains: SceneRow[];
    scenes: SceneRow[];
    stations: StationRow[];
    onclose: () => void;
    oncreated: (scene: SceneRow) => void;
  }
  let { templates, builtins, layouts, mains, scenes, stations, onclose, oncreated }: Props = $props();

  let step = $state<1 | 2 | 3>(1);
  let kind = $state<TemplateKind>("4");
  let choice = $state.raw<LayoutChoice | null>(null);
  let name = $state("");
  let slug = $state("");
  let nameTouched = $state(false);
  let slugTouched = $state(false);
  let own = $state<(string | null)[]>([]);
  let source = $state<{ scene_id: number; slot: number } | null>(null);
  let busy = $state(false);

  const validSlug = $derived(isSlug(slug));
  const fixed = $derived(
    kind === "view" ? [] : builtins.filter((l) => (l.slots >= 4 ? "4" : String(l.slots)) === kind),
  );
  const slotCount = $derived(
    choice?.kind === "template" ? choice.template.definition.slots : (layouts.find((l) => choice?.kind === "layout" && l.id === choice.key)?.slots ?? 0),
  );
  const example = (k: TemplateKind): Template | undefined => {
    const all = templates.filter((tpl) => kindOf(tpl) === k);
    return all.find((tpl) => tpl.featured) ?? all[0];
  };

  function pickKind(next: TemplateKind): void {
    kind = next;
    choice = null;
    step = 2;
  }

  function pick(next: LayoutChoice): void {
    choice = next;
    own = Array.from({ length: slotCount }, (_, i) => own[i] ?? null);
    source = null;
    if (next.kind === "template" && next.template.perspective === "player" && mains.length) {
      // The first player of that side who has no view yet.
      const side = next.template.side ?? "left";
      const free = mains.flatMap((s) =>
        (layouts.find((l) => l.id === s.layout)?.pairs ?? [])
          .map((p) => (side === "right" ? p[1] : p[0]))
          .map((slot) => ({ scene_id: s.id, slot, taken: scenes.some((v) => v.source_scene_id === s.id && v.source_slot === slot) })),
      );
      const best = free.find((f) => !f.taken) ?? free[0];
      if (best) source = { scene_id: best.scene_id, slot: best.slot };
    }
    step = 3;
  }

  // The name follows the choice until the user types one.
  $effect(() => {
    const c = choice;
    const src = source;
    untrack(() => {
      if (!c || nameTouched) return;
      const main = mains.find((s) => s.id === src?.scene_id);
      if (main && src) name = t("studio.view_name", { scene: main.name, n: src.slot + 1 });
      else if (c.kind === "template") name = withoutSide(i18n.locale === "en" ? c.template.name_en : c.template.name_de);
      else {
        const l = layouts.find((x) => x.id === c.key);
        name = (i18n.locale === "en" ? l?.title_en : l?.title_de) ?? c.key;
      }
      autoSlug();
    });
  });

  function autoSlug(): void {
    if (slugTouched) return;
    const base = slugify(name);
    slug = base;
    for (let n = 2; scenes.some((s) => s.slug === slug || s.aliases.includes(slug)); n += 1) slug = `${base}-${n}`;
  }

  /** A player on the other side gets the mirrored variant of the template. */
  function templateFor(tpl: Template): Template {
    if (tpl.perspective !== "player" || !source) return tpl;
    const main = mains.find((s) => s.id === source?.scene_id);
    const side = sideOf(layouts.find((l) => l.id === main?.layout)?.pairs, source.slot);
    return templates.find((x) => x.id === tpl.id.replace(/_(left|right)$/, `_${side}`)) ?? tpl;
  }
  const shown = $derived(choice?.kind === "template" ? templateFor(choice.template) : null);

  async function create(): Promise<void> {
    if (!choice || busy) return;
    busy = true;
    try {
      const main = mains.find((s) => s.id === source?.scene_id);
      const scene = await api<SceneRow>("/api/scenes", {
        method: "POST",
        body: {
          name: name.trim(),
          slug: slug.trim(),
          ...(shown ? { template: shown.id } : { layout: (choice as { key: string }).key }),
          settings: { style: main?.settings.style ?? "nes" },
          ...(source
            ? { source }
            : { slots: own.map((station_id, slot) => ({ slot, station_id })).filter((s) => s.station_id) }),
        },
      });
      oncreated(scene);
    } catch (e) {
      toasts.error(e);
    } finally {
      busy = false;
    }
  }
</script>

<Modal title={t("studio.new_scene")} {onclose} wide>
  <ol class="steps">
    {#each [1, 2, 3] as const as n (n)}
      <li class:on={step === n}>
        <button class="link" disabled={n > step} aria-current={step === n ? "step" : undefined} onclick={() => (step = n)}>{n}. {tDynamic(`studio.step_${n}`, "")}</button>
      </li>
    {/each}
  </ol>

  {#if step === 1}
    <div class="kinds">
      {#each TEMPLATE_KINDS as k (k)}
        {@const tpl = example(k)}
        <button class="kind" onclick={() => pickKind(k)}>
          {#if tpl}<Thumb config={definitionPreview(tpl.definition, "")} />{/if}
          <strong>{tDynamic(`studio.kind_${k}`, k)}</strong>
          <span class="muted small">{tDynamic(`studio.kind_${k}_hint`, "")}</span>
        </button>
      {/each}
    </div>
  {:else if step === 2}
    <TemplatePicker {templates} builtins={fixed} selected={choice} {kind} onpick={pick} />
  {:else}
    <div class="who">
      <div>
        {#if shown}
          <Thumb config={definitionPreview(shown.definition, name)} />
          <p class="muted small">{i18n.locale === "en" ? shown.name_en : shown.name_de}</p>
        {/if}
      </div>
      <div class="fields">
        {#if kind === "view" && mains.length}
          <div class="seg">
            <button aria-pressed={!!source} class:on={!!source} onclick={() => { if (choice) pick(choice); }}>{t("studio.follows")}</button>
            <button aria-pressed={!source} class:on={!source} onclick={() => (source = null)}>{t("studio.own_stations")}</button>
          </div>
        {/if}
        {#if source}
          <SourceFields bind:source {mains} {layouts} {stations} />
          <p class="muted small">{t("studio.follows_hint")}</p>
        {:else}
          {#each own as _, i (i)}
            <label class="field">
              {kind === "view" ? (i === 0 ? t("studio.player") : t("studio.opponent")) : t("studio.player_n", { n: i + 1 })}
              <select bind:value={own[i]}>
                <option value={null}>{t("studio.station_later")}</option>
                {#each stations as st (st.id)}<option value={st.id}>{st.name ?? st.id}</option>{/each}
              </select>
            </label>
          {/each}
        {/if}
        <label class="field">
          {t("common.name")}
          <input bind:value={name} maxlength="128" oninput={() => { nameTouched = true; autoSlug(); }} />
        </label>
        <label class="field">
          {t("studio.url_name")}
          <input bind:value={slug} maxlength="64" pattern="[a-z0-9][a-z0-9\-]*" oninput={() => (slugTouched = true)} />
          <span class="muted small">/o/{slug || "…"}</span>
        </label>
      </div>
    </div>
  {/if}

  {#snippet footer()}
    {#if step > 1}<button onclick={() => (step = step === 3 ? 2 : 1)}>← {t("studio.back")}</button>{/if}
    <button onclick={onclose}>{t("common.cancel")}</button>
    {#if step === 3}
      <button class="primary" disabled={busy || !name.trim() || !validSlug || !choice} onclick={create}>{t("studio.create")}</button>
    {/if}
  {/snippet}
</Modal>

<style>
  .steps {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 20px;
    margin: 0 0 14px;
    padding: 0;
    list-style: none;
  }
  .steps .on button {
    color: var(--accent);
    font-weight: 600;
  }
  .steps button:disabled {
    opacity: 0.5;
  }
  .kinds {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 12px;
  }
  .kind {
    display: grid;
    gap: 6px;
    padding: 8px;
    text-align: left;
    align-content: start;
    background: var(--panel-2);
  }
  .kind:hover {
    border-color: var(--accent);
  }
  .who {
    display: grid;
    grid-template-columns: minmax(0, 3fr) minmax(260px, 2fr);
    gap: 18px;
  }
  .fields {
    display: grid;
    gap: 12px;
    align-content: start;
  }
  @media (max-width: 800px) {
    .who {
      grid-template-columns: 1fr;
    }
  }
</style>
