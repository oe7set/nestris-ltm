<script lang="ts">
  // The frame of both editors (scene, layout): one toolbar line, optional
  // banners, and below it the stage between two side panels. A flex column:
  // the stage always gets the whole height that is left, however many banners
  // there are. The panels can be dragged wider and folded away (uiPrefs).
  import type { Snippet } from "svelte";
  import { fillHeight } from "../../lib/fillHeight";
  import { t } from "../../lib/i18n.svelte";
  import { PANEL_MAX, PANEL_MIN, uiPrefs, type PanelSide } from "../../lib/uiPrefs.svelte";
  import ShortcutHelp from "./ShortcutHelp.svelte";

  interface Props {
    bar: Snippet;
    banners?: Snippet;
    left: Snippet;
    center: Snippet;
    right: Snippet;
  }
  let { bar, banners, left, center, right }: Props = $props();

  const px = (side: PanelSide): string | null => {
    const width = uiPrefs.panelWidth(side);
    return width === null ? null : `${width}px`;
  };

  let help = $state(false);
  let drag: { side: PanelSide; x: number; width: number } | null = null;

  function onkeydown(e: KeyboardEvent): void {
    const target = e.target as HTMLElement | null;
    if (document.querySelector("dialog[open]")) return;
    // Ctrl + \ as in other editors; on a German keyboard the key beside Enter (#).
    if ((e.ctrlKey || e.metaKey) && (e.key === "\\" || e.code === "Backslash")) {
      e.preventDefault();
      uiPrefs.togglePanels();
    } else if (e.key === "?" && !(target && (["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) || target.isContentEditable))) {
      e.preventDefault();
      help = true;
    }
  }

  /** A file dropped beside the stage must not replace the editor with itself. */
  function guardFiles(e: DragEvent): void {
    if (e.defaultPrevented || !e.dataTransfer?.types.includes("Files")) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "none";
  }

  function startDrag(e: PointerEvent, side: PanelSide): void {
    if (e.button !== 0) return;
    const panel = (e.currentTarget as HTMLElement).closest(".body")?.querySelector<HTMLElement>(`aside.${side}`);
    if (!panel) return;
    drag = { side, x: e.clientX, width: panel.offsetWidth };
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
  }
  function onDrag(e: PointerEvent): void {
    if (!drag) return;
    const dx = e.clientX - drag.x;
    uiPrefs.setPanelWidth(drag.side, drag.width + (drag.side === "left" ? dx : -dx), false);
  }
  function endDrag(): void {
    if (drag) uiPrefs.save();
    drag = null;
  }
  function onSplitKey(e: KeyboardEvent, side: PanelSide): void {
    const dir = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!dir) return;
    e.preventDefault();
    e.stopPropagation(); // the arrows must not move the selection
    const now = (e.currentTarget as HTMLElement).closest(".body")?.querySelector<HTMLElement>(`aside.${side}`)?.offsetWidth ?? 270;
    uiPrefs.setPanelWidth(side, now + 16 * (side === "left" ? dir : -dir));
  }
</script>

<svelte:window {onkeydown} ondragover={guardFiles} ondrop={guardFiles} />

{#snippet split(side: PanelSide)}
  {@const open = uiPrefs.panelOpen(side)}
  <div class="split {side}" class:closed={!open}>
    {#if open}
      <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
      <div
        class="grip"
        role="separator"
        aria-orientation="vertical"
        aria-label={t("studio.panel_resize")}
        aria-valuenow={uiPrefs.panelWidth(side) ?? undefined}
        aria-valuemin={PANEL_MIN}
        aria-valuemax={PANEL_MAX}
        tabindex="0"
        title={t("studio.panel_resize")}
        onpointerdown={(e) => startDrag(e, side)}
        onpointermove={onDrag}
        onpointerup={endDrag}
        onpointercancel={endDrag}
        ondblclick={() => uiPrefs.setPanelWidth(side, null)}
        onkeydown={(e) => onSplitKey(e, side)}
      ></div>
    {/if}
    <button class="fold" title={open ? t("studio.panel_close") : t("studio.panel_open")} aria-label={open ? t("studio.panel_close") : t("studio.panel_open")} aria-expanded={open} onclick={() => uiPrefs.togglePanel(side)}>
      {(side === "left") === open ? "‹" : "›"}
    </button>
  </div>
{/snippet}

<div class="studio fill-page" use:fillHeight>
  <div class="bar">
    {@render bar()}
    <button class="icon help" title="{t('keys.title')} (?)" aria-label={t("keys.title")} onclick={() => (help = true)}>?</button>
  </div>
  {#if banners}{@render banners()}{/if}
  <div class="body" style:--left={px("left")} style:--right={px("right")}>
    <aside class="left" class:closed={!uiPrefs.panelOpen("left")}>{@render left()}</aside>
    {@render split("left")}
    <section class="center">{@render center()}</section>
    {@render split("right")}
    <aside class="right" class:closed={!uiPrefs.panelOpen("right")}>{@render right()}</aside>
  </div>
</div>

{#if help}<ShortcutHelp onclose={() => (help = false)} />{/if}

<style>
  .studio {
    display: flex;
    flex-direction: column;
    gap: 8px;
    height: var(--fill-h, calc(100vh - 60px));
    min-height: 480px;
  }
  .bar {
    flex: none;
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .bar :global(> *) {
    flex: none;
  }
  .bar :global(.spacer) {
    flex: 1 1 0;
  }
  .bar :global(h1) {
    flex: 0 1 auto;
    min-width: 6ch;
    max-width: 28ch;
    margin: 0;
    font-size: 18px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .bar :global(.seg) {
    flex-wrap: nowrap;
  }
  .bar :global(.sep) {
    width: 1px;
    height: 24px;
    background: var(--line);
  }
  .bar :global(.icon) {
    min-width: 34px;
    padding: 4px 8px;
    justify-content: center;
  }
  .bar :global(.icon.on) {
    border-color: var(--accent);
    color: var(--accent);
  }
  .bar .help {
    order: 1;
  }
  .studio > :global(.banner) {
    flex: none;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
    padding: 6px 12px;
    border: 1px solid var(--accent);
    border-radius: 8px;
  }
  .studio > :global(.hint) {
    flex: none;
    margin: 0;
  }
  .body {
    flex: 1 1 0;
    display: flex;
    min-height: 0;
  }
  aside {
    flex: none;
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    gap: 6px;
    min-height: 0;
  }
  /* On small windows a wide panel leaves the stage its room. */
  .left {
    width: min(var(--left, clamp(200px, 15vw, 270px)), 30vw);
  }
  .right {
    width: min(var(--right, clamp(240px, 18vw, 320px)), 32vw);
  }
  aside.closed {
    display: none;
  }
  aside :global(.scroll) {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 10px;
    align-content: start;
    overflow: hidden auto;
    min-height: 0;
    padding-right: 2px;
  }
  .split {
    position: relative;
    flex: none;
    width: 14px;
  }
  .grip {
    position: absolute;
    inset: 0;
    cursor: col-resize;
    touch-action: none;
  }
  .grip::after {
    content: "";
    position: absolute;
    left: 6px;
    top: 0;
    bottom: 0;
    width: 2px;
    border-radius: 1px;
  }
  .grip:hover::after,
  .grip:focus-visible::after {
    background: var(--accent);
  }
  .grip:focus {
    outline: none;
  }
  .fold {
    position: absolute;
    top: 50%;
    left: 0;
    translate: 0 -50%;
    width: 14px;
    height: 44px;
    padding: 0;
    justify-content: center;
    border-radius: 4px;
    font-size: 12px;
    color: var(--muted);
  }
  .fold:hover {
    color: var(--accent);
  }
  .center {
    flex: 1 1 0;
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-width: 0;
    min-height: 0;
  }
  .center :global(> .stage-wrap) {
    flex: 1 1 0;
  }
  .center :global(> .errors) {
    flex: none;
    max-height: 30%;
    overflow: auto;
  }
  .center :global(.errors ul) {
    margin: 6px 0 0;
    padding-left: 18px;
  }
  .center :global(.errors .link) {
    background: none;
    border: 0;
    padding: 0;
    color: var(--accent);
    text-decoration: underline;
  }
  /* Narrow window: everything below each other, panels always open. */
  @media (max-width: 1000px) {
    .studio {
      height: auto;
    }
    .bar {
      flex-wrap: wrap;
    }
    .body {
      flex: none;
      flex-direction: column;
      gap: 10px;
    }
    .split {
      display: none;
    }
    aside,
    aside.closed {
      display: grid;
      width: auto;
    }
    .center {
      flex: none;
      height: 60vh;
      order: -1;
    }
  }
</style>
