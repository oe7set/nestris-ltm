<script lang="ts">
  // Which player of which main scene a player view follows.
  import { t } from "../../lib/i18n.svelte";
  import { partnerOf, type LayoutInfo, type SceneRow } from "../../lib/studio";
  import type { StationRow } from "../../lib/types";

  interface Props {
    source: { scene_id: number; slot: number } | null;
    mains: SceneRow[];
    layouts: LayoutInfo[];
    stations: StationRow[];
  }
  let { source = $bindable(), mains, layouts, stations }: Props = $props();

  const main = $derived(mains.find((s) => s.id === source?.scene_id));
  const pairs = $derived(layouts.find((l) => l.id === main?.layout)?.pairs ?? []);
  const players = $derived(pairs.flat().sort((a, b) => a - b));

  function station(slot: number | null): string {
    const id = main?.slots.find((s) => s.slot === slot)?.station_id;
    return id ? (stations.find((s) => s.id === id)?.name ?? id) : t("studio.no_station");
  }

  function pickScene(id: number): void {
    const next = mains.find((s) => s.id === id);
    if (next) source = { scene_id: id, slot: layouts.find((l) => l.id === next.layout)?.pairs[0]?.[0] ?? 0 };
  }
</script>

<label class="field">{t("studio.main_scene")}
  <select value={source?.scene_id} onchange={(e) => pickScene(Number(e.currentTarget.value))}>
    {#each mains as s (s.id)}<option value={s.id}>{s.name}</option>{/each}
  </select>
</label>
<label class="field">{t("studio.player")}
  <select
    value={source?.slot}
    onchange={(e) => { if (source) source = { ...source, slot: Number(e.currentTarget.value) }; }}
  >
    {#each players as slot (slot)}
      <option value={slot}>{t("studio.player_at", { n: slot + 1, station: station(slot), opponent: station(partnerOf(pairs, slot)) })}</option>
    {/each}
  </select>
</label>
