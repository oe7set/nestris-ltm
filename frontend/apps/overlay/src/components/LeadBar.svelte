<script lang="ts">
  // Tug of war of a pair: the seam between the two colours moves towards the
  // player who is behind; six tetrises of lead fill the bar.
  import { fmt } from "../lib/format";
  import { pullColors, type PullColors } from "../lib/pull";
  import type { SlotView } from "../lib/view";

  interface Props {
    a: SlotView;
    b: SlotView;
    width: number;
    height: number;
    showValue?: boolean;
    /** Player a on the right (views of the right player). */
    flip?: boolean;
    nes?: boolean;
    /** Colours by lead instead of by player (lib/pull.ts). */
    colorMode?: unknown;
    colors?: PullColors;
  }
  let { a, b, width, height, showValue = true, flip = false, nes = false, colorMode = null, colors = {} }: Props = $props();

  const FULL = 6;
  const counts = (v: SlotView): boolean => v.status === "playing" || v.status === "finished";
  const diff = $derived(counts(a) && counts(b) ? (a.score ?? 0) - (b.score ?? 0) : 0); // > 0: a leads
  const behind = $derived(diff > 0 ? b : a);
  const lead = $derived(Math.abs(diff) / (1200 * ((behind.level ?? 0) + 1)));
  /** Share of player a's colour, 6..94 %, so both stay visible. */
  const share = $derived(50 + Math.sign(diff) * Math.min(1, lead / FULL) * 44);
  const left = $derived(flip ? 100 - share : share);
  const label = $derived(diff === 0 ? "±0" : `+${fmt(Math.abs(diff))}`);
  // The value stands on the leader's (larger) half.
  const onLeft = $derived(diff > 0 !== flip);
  const halves = $derived(pullColors(colorMode, diff, flip, colors));
  const px = $derived.by((): number => {
    // On a narrow bar the value may reach over the seam rather than be tiny.
    const room = width < 400 ? width * 0.8 : width * 0.46;
    const size = Math.min(height * 0.5, room / (Math.max(8, label.length) * (nes ? 1 : 0.56)));
    return nes ? Math.max(8, Math.floor(size / 8) * 8) : Math.max(10, Math.floor(size));
  });
</script>

<div class="lead" class:flip>
  <span class="part one" style:width="{left}%" style:background-color={halves?.left}></span>
  <span class="part two" style:background-color={halves?.right}></span>
  <span class="mid"></span>
  <span class="seam" style:left="{left}%"></span>
  {#if showValue}
    <span class="num" class:even={diff === 0} class:right={diff !== 0 && !onLeft} style:font-size="{px}px">{label}</span>
  {/if}
</div>

<style>
  .lead {
    --one: var(--side-a);
    --two: var(--side-b);
    position: relative;
    flex: 1;
    display: flex;
    overflow: hidden;
    min-width: 0;
  }
  .lead.flip {
    --one: var(--side-b);
    --two: var(--side-a);
  }
  .part {
    height: 100%;
    transition:
      width 0.4s ease-out,
      background-color 0.4s ease-out;
  }
  .one {
    background-color: var(--one);
  }
  .two {
    flex: 1;
    background-color: var(--two);
  }
  .mid,
  .seam {
    position: absolute;
    top: 0;
    bottom: 0;
    translate: -50% 0;
  }
  .mid {
    left: 50%;
    width: 2px;
    background: #0008;
  }
  .seam {
    width: 6px;
    background: #fff;
    transition: left 0.4s ease-out;
  }
  .num {
    position: absolute;
    left: 10px;
    top: 50%;
    translate: 0 -50%;
    padding: 0.2em 0.35em;
    color: #fff;
    background: #000c;
    line-height: 1;
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }
  .num.right {
    left: auto;
    right: 10px;
  }
  .num.even {
    left: 50%;
    translate: -50% -50%;
  }
</style>
