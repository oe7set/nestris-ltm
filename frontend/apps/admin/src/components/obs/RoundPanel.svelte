<script lang="ts">
  // Rounds in the dock: next round (per pair) and "this slot plays again".
  // Self-contained on purpose: used once in routes/ObsDock.svelte, and nothing
  // else there depends on it, so it can change or go without side effects.
  import { api } from "../../lib/api";
  import { t } from "../../lib/i18n.svelte";
  import type { SceneState } from "../../lib/obs";
  import type { LayoutInfo, SceneRow } from "../../lib/studio";
  import { toasts } from "../../lib/toast.svelte";

  interface Props {
    scene: SceneRow;
    layout: LayoutInfo | undefined;
    live: SceneState | undefined;
  }
  let { scene, layout, live }: Props = $props();
  let busy = $state(false);

  async function post(path: string, body?: unknown): Promise<void> {
    busy = true;
    try {
      await api(`/api/scenes/${encodeURIComponent(scene.slug)}/${path}`, { method: "POST", body });
      toasts.ok(t("common.saved"));
    } catch (e) {
      toasts.error(e);
    } finally {
      busy = false;
    }
  }
</script>

<section class="panel">
  <details>
    <summary>{t("obs.rounds")}</summary>
    {#if live?.scene.qualifying}
      <p class="muted small">{t("regie.quali_hint")}</p>
    {:else}
      <div class="row">
        <button class="primary" disabled={busy} onclick={() => post("rounds")}>{t("scenes.new_round")}</button>
        {#if (layout?.pairs.length ?? 0) > 1}
          {#each layout?.pairs ?? [] as pair, index (index)}
            <button disabled={busy} onclick={() => post(`rounds?group=${index}`)}>
              {t("scenes.new_round_pair", { a: pair[0] + 1, b: pair[1] + 1 })}
            </button>
          {/each}
        {/if}
      </div>
      {#each live?.slots.filter((s) => s.status === "playing" || s.status === "finished") ?? [] as s (s.slot)}
        <button class="link small" disabled={busy} onclick={() => post("reset-slot", { slot: s.slot })}>
          {t("scenes.reset_slot")}: {s.name ?? s.slot + 1}
        </button>
      {/each}
    {/if}
  </details>
</section>
