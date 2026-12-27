<script lang="ts">
  // A button that opens a small panel or menu; a click outside or Esc closes it.
  import type { Snippet } from "svelte";

  interface Props {
    label: string;
    title?: string;
    /** Role of the panel: a list of commands or a group of settings. */
    kind?: "menu" | "dialog";
    align?: "left" | "right";
    children: Snippet<[() => void]>;
  }
  let { label, title, kind = "dialog", align = "right", children }: Props = $props();

  let open = $state(false);
  let box = $state<HTMLElement>();
  let button = $state<HTMLButtonElement>();
  const close = (): void => void (open = false);

  function onkey(e: KeyboardEvent): void {
    if (!open || e.key !== "Escape") return;
    e.stopImmediatePropagation(); // Esc closes this first, the page keeps its selection
    close();
    button?.focus();
  }
</script>

<svelte:window onpointerdowncapture={(e) => open && !box?.contains(e.target as Node) && close()} onkeydowncapture={onkey} />

<div class="popover" bind:this={box}>
  <button bind:this={button} aria-haspopup={kind} aria-expanded={open} aria-label={title} {title} onclick={() => (open = !open)}>{label}</button>
  {#if open}
    <div class="pop {kind} {align}" role={kind} aria-label={title ?? label}>{@render children(close)}</div>
  {/if}
</div>

<style>
  .popover {
    position: relative;
    flex: none;
  }
  .popover > button {
    white-space: nowrap;
  }
  .pop {
    position: absolute;
    top: calc(100% + 4px);
    z-index: 20;
    display: grid;
    gap: 12px;
    width: max-content;
    max-width: min(420px, 90vw);
    padding: 12px;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 8px;
    box-shadow: 0 8px 24px rgb(0 0 0 / 0.5);
  }
  .right {
    right: 0;
  }
  .left {
    left: 0;
  }
  .menu {
    gap: 0;
    min-width: 220px;
    padding: 4px;
  }
  .menu :global(button) {
    text-align: left;
    border: 0;
    background: none;
    padding: 8px 10px;
  }
  .menu :global(button:hover:not(:disabled)) {
    background: var(--panel-2);
  }
  .menu :global(button.danger-text) {
    color: var(--bad);
  }
</style>
