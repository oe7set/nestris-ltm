<script lang="ts">
  // "Set up OBS": choose contents, see what is new, create the OBS scenes.
  // Only ever adds scenes; what is in OBS already is listed and left alone.
  import { onMount } from "svelte";
  import { api } from "../../lib/api";
  import { i18n, t } from "../../lib/i18n.svelte";
  import type { SetupRow } from "../../lib/obs";
  import { toasts } from "../../lib/toast.svelte";

  let { ondone }: { ondone: () => void } = $props();
  let rows = $state<SetupRow[]>([]);
  let off = $state<Record<string, boolean>>({});
  let busy = $state(false);
  const chosen = $derived(rows.filter((r) => !r.exists_in && !off[r.item]));

  async function load(): Promise<void> {
    try {
      rows = await api<SetupRow[]>("/api/obs/setup", { query: { lang: i18n.locale } });
    } catch (e) {
      toasts.error(e);
    }
  }
  async function apply(): Promise<void> {
    busy = true;
    try {
      const { created } = await api<{ created: string[] }>("/api/obs/setup", {
        method: "POST",
        body: { items: chosen.map((r) => r.item), lang: i18n.locale },
      });
      toasts.ok(t("obs.setup_done", { n: created.length }));
      ondone();
    } catch (e) {
      toasts.error(e);
      await load();
    } finally {
      busy = false;
    }
  }
  onMount(() => void load());
</script>

<p class="muted small">{t("obs.setup_hint")}</p>
<ul>
  {#each rows as r (r.item)}
    <li>
      <label>
        <input
          type="checkbox"
          disabled={!!r.exists_in || busy}
          checked={!r.exists_in && !off[r.item]}
          onchange={(e) => (off[r.item] = !e.currentTarget.checked)}
        />
        <span>
          {r.scene_name}
          <span class="muted small">{r.exists_in ? t("obs.setup_exists", { name: r.exists_in }) : t("obs.setup_new")}</span>
        </span>
      </label>
    </li>
  {/each}
</ul>
<div class="row">
  <button class="primary" disabled={busy || !chosen.length} onclick={apply}>{t("obs.setup_run", { n: chosen.length })}</button>
  <button disabled={busy} onclick={ondone}>{t("common.close")}</button>
</div>

<style>
  ul {
    list-style: none;
    margin: 8px 0;
    padding: 0;
    display: grid;
    gap: 6px;
  }
  label {
    display: flex;
    gap: 8px;
    align-items: baseline;
  }
  label .small {
    display: block;
  }
</style>
