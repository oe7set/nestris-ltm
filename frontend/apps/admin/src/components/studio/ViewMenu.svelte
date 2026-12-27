<script lang="ts">
  // "View" of the studio: what the editor shows and how it behaves. Nothing
  // here changes the scene or the layout.
  import { t, tDynamic } from "../../lib/i18n.svelte";
  import { uiPrefs, type RatioMode } from "../../lib/uiPrefs.svelte";
  import GuideTools from "../GuideTools.svelte";
  import Popover from "../Popover.svelte";

  interface Props {
    background: "dark" | "checker";
    showGrid: boolean;
    /** False: a built-in layout, nothing to move (no grid, no snapping). */
    editable?: boolean;
  }
  let { background = $bindable(), showGrid = $bindable(), editable = true }: Props = $props();

  const RATIO_MODES: RatioMode[] = ["auto", "keep", "free"];
</script>

<Popover label="{t('studio.view')} ▾" title={t("studio.view")}>
  <div class="field">
    <span>{t("studio.view_background")}</span>
    <div class="seg">
      <button aria-pressed={background === "checker"} class:on={background === "checker"} onclick={() => (background = "checker")}>{t("studio.bg_checker")}</button>
      <button aria-pressed={background === "dark"} class:on={background === "dark"} onclick={() => (background = "dark")}>{t("scenes.bg_dark")}</button>
    </div>
  </div>
  <GuideTools />
  {#if editable}
    <label class="check"><input type="checkbox" bind:checked={showGrid} /> {t("builder.grid")}</label>
    <label class="check" title={t("studio.snap_hint")}>
      <input type="checkbox" checked={uiPrefs.studioSnap} onchange={() => uiPrefs.toggle("studioSnap")} /> {t("studio.snap")}
    </label>
    <div class="field" title={t("studio.ratio_hint")}>
      <span>{t("studio.view_ratio")}</span>
      <div class="seg">
        {#each RATIO_MODES as m (m)}
          <button class:on={uiPrefs.studioRatio === m} aria-pressed={uiPrefs.studioRatio === m} onclick={() => uiPrefs.setRatio(m)}>{tDynamic(`studio.ratio_${m}`, m)}</button>
        {/each}
      </div>
    </div>
  {/if}
</Popover>

<style>
  .field {
    display: grid;
    gap: 4px;
    justify-items: start;
  }
  .check {
    display: flex;
    gap: 6px;
    align-items: center;
  }
</style>
