<script lang="ts">
  // "Stations & flow" tab of the studio: who plays in the scene. Either
  // stations of its own per slot, or a player view that follows one player of
  // a main scene; then stations, rounds and hearts are the main scene's.
  import { SLOT_COLORS } from "../../lib/editor/layoutEditor.svelte";
  import { t, tDynamic } from "../../lib/i18n.svelte";
  import { FLOWS, MODES, type Flow, type LayoutInfo, type SceneRow, type SlotRow } from "../../lib/studio";
  import type { StationRow } from "../../lib/types";
  import SourceFields from "./SourceFields.svelte";

  interface Props {
    slots: SlotRow[];
    flow: Flow;
    mode: string;
    source: { scene_id: number; slot: number } | null;
    /** The layout has a round mode (everyone against everyone). */
    supportsModes: boolean;
    stations: StationRow[];
    /** Scenes a player view can follow. */
    mains: SceneRow[];
    layouts: LayoutInfo[];
    /** Other scenes follow this one, or its layout has too many slots. */
    canFollow: boolean;
  }
  let {
    slots = $bindable(), flow = $bindable(), mode = $bindable(), source = $bindable(),
    supportsModes, stations, mains, layouts, canFollow,
  }: Props = $props();

  const first = $derived(mains[0]);

  function follow(on: boolean): void {
    if (!on) source = null;
    else if (first) source = { scene_id: first.id, slot: layouts.find((l) => l.id === first.layout)?.pairs[0]?.[0] ?? 0 };
  }
</script>

{#if source || (canFollow && mains.length)}
  <section class="panel block">
    <h2>{t("studio.shows_whom")}</h2>
    <div class="seg">
      <button aria-pressed={!source} class:on={!source} onclick={() => follow(false)}>{t("studio.own_stations")}</button>
      <button aria-pressed={!!source} class:on={!!source} onclick={() => follow(true)}>{t("studio.follows")}</button>
    </div>
    {#if source}
      <SourceFields bind:source {mains} {layouts} {stations} />
      <p class="muted small">{t("studio.follows_hint")}</p>
    {/if}
  </section>
{/if}

{#if !source}
  <section class="panel block">
    <h2>{t("studio.stations")}</h2>
    <p class="muted small">{t("studio.stations_hint")}</p>
    {#each slots as slot (slot.slot)}
      <div class="slot">
        <span class="no" style:--c={SLOT_COLORS[slot.slot % SLOT_COLORS.length]}><span class="dot"></span>{t("studio.slot_long", { n: slot.slot + 1 })}</span>
        <select bind:value={slot.station_id} aria-label={t("studio.slot_long", { n: slot.slot + 1 })}>
          <option value={null}>–</option>
          {#each stations as st (st.id)}<option value={st.id}>{st.name ?? st.id}</option>{/each}
        </select>
        <input placeholder={t("scenes.name_override")} title={t("scenes.name_override_hint")} bind:value={slot.name_override} maxlength="64" />
      </div>
    {/each}
  </section>
  <section class="panel block">
    <h2>{t("regie.flow")}</h2>
    <select bind:value={flow} aria-label={t("regie.flow")}>
      {#each FLOWS as f (f)}<option value={f}>{tDynamic(`regie.flow_${f}`, f)}</option>{/each}
    </select>
    <p class="muted small">{tDynamic(`studio.flow_hint_${flow}`, "")}</p>
    {#if supportsModes && flow !== "quali"}
      <label class="field">{t("scenes.mode")}
        <select bind:value={mode}>
          {#each MODES as m (m)}<option value={m}>{tDynamic(`scenes.mode.${m}`, m)}</option>{/each}
        </select>
      </label>
    {/if}
  </section>
{/if}

<style>
  .block {
    display: grid;
    gap: 10px;
  }
  h2 {
    margin: 0;
    font-size: 15px;
  }
  .slot {
    display: grid;
    grid-template-columns: 70px minmax(0, 1fr);
    gap: 4px 8px;
    align-items: center;
  }
  .slot input {
    grid-column: 2;
    min-width: 0;
  }
  .no {
    font-size: 13px;
    white-space: nowrap;
  }
  .dot {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--c);
    margin-right: 6px;
  }
</style>
