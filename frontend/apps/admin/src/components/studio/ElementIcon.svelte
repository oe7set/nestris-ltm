<script lang="ts">
  // One small drawing per element type (layer list, palette).
  import type { ElementType } from "../../lib/studio";

  let { type }: { type: ElementType } = $props();

  const PATHS: Record<ElementType, string> = {
    board: "M4 1.5h8v13H4zM4 11h3v3.5M7 11h2v-2h3",
    next: "M2 5h12v3H2zM6 8h4v3H6z",
    stat: "M3 13V8M6.5 13V3M10 13V6M13.5 13v-3",
    name: "M8 8a2.7 2.7 0 1 0 0-5.4A2.7 2.7 0 0 0 8 8ZM2.8 14c.4-3 2.4-4.3 5.2-4.3s4.8 1.3 5.2 4.3",
    hearts: "M8 13.5 2.6 8.1a3 3 0 0 1 4.3-4.3L8 5l1.1-1.2a3 3 0 0 1 4.3 4.3Z",
    nametag: "M1.5 4h13v8h-13zM4 7h8M5.5 9.5h5",
    camera: "M1.5 4.5h9v7h-9zM10.5 7l4-2v6l-4-2",
    versus: "M2 3l2.5 9L7 3M14 4.5c-3-2-5 0-4 1.8s4 1.5 4 3.8-3 2.8-4.6 1.2",
    diff_graph: "M1.5 14.5V2M1.5 11l4-4 3 2.5L14 3",
    lead_bar: "M1.5 5.5h13v5h-13zM9.5 3v10",
    title: "M3 3.5h10M8 3.5v9.5M6 13h4",
    round: "M8 14A6 6 0 1 0 8 2a6 6 0 0 0 0 12ZM8 5v3.4l2.3 1.4",
    text: "M2 4h12M2 8h12M2 12h7",
    frame: "M2 2.5h12v11H2zM4.5 5h7v6h-7z",
    ranking: "M2 14V9h4v5M6 14V4h4v10M10 14V7h4v7",
    image: "M1.5 3h13v10h-13zM1.5 11l3.7-3.7 3 3 2-2 4.3 3.7M10.7 6h.1",
  };
</script>

<svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true"><path d={PATHS[type]} /></svg>

<style>
  svg {
    flex: none;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.4;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
</style>
