<script lang="ts">
  // One element of an own layout (layout builder), filling its box w x h.
  import { NextPiece } from "@nestris-ltm/nes";
  import { boardCell, fitFont, heartPixel, NAME_CHARS, STAT_CHARS, textMode, textPx } from "../lib/fit";
  import { fmt, hud, pct, roundLabel, text, type Lang, type TextKey } from "../lib/format";
  import type { LayoutElement, StatField } from "../lib/layoutdef";
  import { look } from "../lib/look.svelte";
  import { scene } from "../lib/scene.svelte";
  import type { SceneState } from "../lib/types";
  import type { SlotView } from "../lib/view";
  import Board from "./Board.svelte";
  import Camera from "./Camera.svelte";
  import DiffGraph from "./DiffGraph.svelte";
  import Hearts from "./Hearts.svelte";
  import LeadBar from "./LeadBar.svelte";
  import Num from "./Num.svelte";
  import Versus from "./Versus.svelte";

  interface Props {
    el: LayoutElement;
    state: SceneState;
    views: SlotView[];
    lang: Lang;
  }
  // "state" is renamed: the name would clash with the $state rune.
  let { el, state: sceneState, views, lang }: Props = $props();

  const p = $derived((el.props ?? {}) as Record<string, unknown>);
  const view = $derived(el.slot !== null && el.slot !== undefined ? views[el.slot] : undefined);
  const pair = $derived(
    el.pair !== null && el.pair !== undefined ? sceneState.scene.pairs[el.pair] : undefined,
  );
  // Same defaults as core/overlay_layout.py (stored definitions carry them).
  const align = $derived(
    (p.align as string | undefined) ??
      (["nametag", "title", "round", "ranking"].includes(el.type) ? "center" : "left"),
  );
  const nes = $derived(look.nes);

  // ---- stat
  const field = $derived((p.field as StatField | undefined) ?? "score");
  const statLabel = $derived(
    (p.label as string | undefined) ??
      (field === "to_advance"
        ? (view?.to_advance ? text(lang, "to_advance") : text(lang, "behind")).toUpperCase()
        : hud(lang, field as TextKey)),
  );
  // The box behind the content: "none" sits inside a frame element (like the
  // built-in stats panels); an older ``boxed: false`` means the same.
  const frame = $derived(
    (p.frame as string | undefined) ?? (el.type === "frame" ? (p.style === "panel" ? "panel" : "nes") : p.boxed === false ? "none" : "nes"),
  );
  // Classes of the box: never the element type, so no style meant for the
  // built-in layouts (".next", ".versus", ".ranking" ...) reaches it.
  const box = $derived(`wbox f-${frame}`);
  const gap = $derived(view?.vs_partner);
  // Tetrises count at the level of the player who is behind, for both sides.
  const partner = $derived.by(() => {
    const own = sceneState.scene.pairs.find((x) => x.includes(el.slot ?? -1));
    return own ? views[own[0] === el.slot ? own[1] : own[0]] : undefined;
  });
  const tetrisGap = $derived(Math.abs((gap && gap.points < 0 ? partner?.vs_partner : gap)?.tetrises ?? 0));
  const statValue = $derived.by((): string => {
    const v = view;
    if (!v) return "–";
    switch (field) {
      case "score": return fmt(v.score);
      case "lines": return fmt(v.lines);
      case "level": return fmt(v.level);
      case "start_level": return fmt(v.start_level);
      case "trt": return pct(v.tetris_rate);
      case "drought": return v.status === "playing" ? fmt(v.drought) : fmt(v.max_drought);
      case "burn": return fmt(v.burn);
      case "pace": return fmt(v.pace);
      case "pieces": return fmt(v.pieces);
      case "gap": return gap && gap.points !== 0 ? (gap.points < 0 ? "+" : "−") + fmt(Math.abs(gap.points)) : "±0";
      case "tetris_gap":
        return gap && gap.points !== 0 ? (gap.points < 0 ? "+" : "−") + tetrisGap.toFixed(1) : "±0";
      case "to_advance":
        // Round modes: tetrises needed to advance; else the gap to the leader.
        if (v.to_advance && v.to_advance.points >= 0) return `${v.to_advance.tetrises_needed} ${text(lang, "tetris")}`;
        if (v.to_leader && v.to_leader.points > 0 && v.status === "playing") return "−" + fmt(v.to_leader.points);
        return "–";
    }
  });
  const isGap = $derived(field === "gap" || field === "tetris_gap");
  const leads = $derived(!!p.highlight && (gap?.points ?? 0) < 0);
  // Colour of a side (frame border, text).
  const tone = $derived(p.tone === "a" || p.tone === "b" ? `var(--side-${p.tone})` : p.tone === "accent" ? "var(--accent)" : null);
  const showLabel = $derived(p.show_label !== false);
  // Text sizes (props text_mode / text_size / chars, see lib/fit.ts).
  const mode = $derived(textMode(p.text_mode));
  const chars = $derived(typeof p.chars === "number" ? p.chars : undefined);
  const sized = (reserved: number, actual: number, w: number, h: number, share: number): number =>
    textPx({ mode, size: p.text_size, reserved: chars ?? reserved, actual, w, h, share, nes });
  const valuePx = $derived(
    sized(STAT_CHARS[field] ?? 4, Math.max(statValue.length, 3), el.w - 16, el.h, showLabel ? 0.5 : 0.7),
  );
  // The label follows a fixed value size; otherwise it fits its own (constant) text.
  const labelPx = $derived(
    mode === "fixed" && typeof p.text_size === "number"
      ? Math.min(fitFont(statLabel.length, el.w - 16, el.h, 0.4, nes), nes ? Math.max(8, Math.floor((valuePx * 0.52) / 8) * 8) : Math.round(valuePx * 0.52))
      : fitFont(statLabel.length, el.w - 16, el.h, showLabel ? 0.26 : 0, nes),
  );

  // ---- names, title, round, text
  const name = $derived.by((): string => {
    if (el.type === "name" && p.show === "station") return view?.station_name ?? "–";
    // A player view without an opponent: nobody, not "Slot 2".
    return view?.name ?? (sceneState.scene.source ? "–" : `Slot ${(el.slot ?? 0) + 1}`);
  });
  const roundOf = $derived.by((): number => {
    if (el.pair !== null && el.pair !== undefined) {
      return sceneState.groups?.find((g) => g.group === el.pair)?.round ?? sceneState.round;
    }
    return sceneState.round;
  });
  const roundText = $derived(roundLabel(lang, sceneState.scene.qualifying, roundOf));
  const titleText = $derived(
    (p.text as string | undefined) ?? sceneState.scene.settings.title ?? sceneState.matches?.[0]?.round_name ?? sceneState.scene.name,
  );
  const hearts = $derived(view?.lives);
  // Name tag: a stable size keeps the row of the hearts even while there are
  // none, so the name neither grows nor moves (prop "rows").
  const reserveRows = $derived(mode !== "fit" && p.rows !== "collapse");
  const showRound = $derived(!!p.show_round && !sceneState.scene.qualifying);
  const heartPx = $derived(heartPixel(hearts?.max ?? 3, el.w * 0.6, el.h * 0.32));
  // The name gets what the box leaves after frame, padding and the other
  // rows, so nothing is cut off at the top or bottom.
  const tagShare = $derived.by((): number => {
    const heartsRow = hearts || reserveRows ? heartPx * 10 : 0;
    // The round row depends on the scene (not on the game): no reserve.
    const roundRow = showRound ? 18 : 0;
    const rows = 1 + (heartsRow ? 1 : 0) + (roundRow ? 1 : 0);
    const room = el.h - 20 - heartsRow - roundRow - 4 * (rows - 1);
    return Math.max(0.1, Math.min(0.55, room / 1.15 / el.h));
  });
  const nickPx = $derived(
    el.type === "name"
      ? sized(NAME_CHARS + (p.show_rank ? 2 : 0), name.length + (p.show_rank ? 2 : 0), el.w - 24, el.h, 0.55)
      : sized(NAME_CHARS, name.length, el.w - 24, el.h, tagShare),
  );

  // ---- next piece: label on top, the piece in the rest of the box
  const nextLabelPx = $derived(p.show_label !== false ? fitFont(4, el.w - 24, el.h, 0.22, nes) : 0);
  // ---- ranking: everyone who plays or finished, best score first
  const ranked = $derived(
    views
      .filter((v) => v.status === "playing" || v.status === "finished")
      .sort((x, y) => (y.score ?? 0) - (x.score ?? 0)),
  );
  const showPoints = $derived(p.show_points !== false);
  const rankChars = $derived(showPoints ? 15 : 8);
  const rankPx = $derived(
    mode === "fixed" && typeof p.text_size === "number"
      ? textPx({ mode, size: p.text_size, reserved: 1, actual: 1, w: el.w, h: el.h, share: 1, nes })
      : p.direction === "column"
      ? fitFont(rankChars, el.w - 48, el.h / Math.max(1, views.length), 0.5, nes)
      : fitFont(rankChars, el.w / Math.max(1, views.length) - 48, el.h, 0.42, nes),
  );

  // ---- board: "stretch" scales the playfield to fill the box (measured size).
  const stretch = $derived(p.fit === "stretch");
  let boardW = $state(0);
  let boardH = $state(0);
  const boardScale = $derived(
    stretch && boardW > 0 && boardH > 0 ? `scale(${el.w / boardW}, ${el.h / boardH})` : null,
  );

  const nextCell = $derived(
    Math.max(4, Math.floor(Math.min((el.w - 28) / 4, (el.h - 24 - nextLabelPx - (nextLabelPx ? 6 : 0)) / 2))),
  );
</script>

<div class="w t-{el.type} a-{align}" class:nes data-type={el.type}>
  {#if el.type === "board" && view}
    <div class="center">
      <div class="fitbox" bind:clientWidth={boardW} bind:clientHeight={boardH} style:transform={boardScale}>
        <Board {view} cell={boardCell(el.w, el.h)} {lang} showNext={false} />
      </div>
    </div>
  {:else if el.type === "next" && view}
    <div class="{box} col next-box">
      {#if nextLabelPx}
        <span class="label" style:font-size="{nextLabelPx}px">{hud(lang, "next")}</span>
      {/if}
      <NextPiece piece={view.next_piece} level={view.level} cell={nextCell} />
    </div>
  {:else if el.type === "stat"}
    <div class="{box} col stat" class:ahead={isGap && (gap?.points ?? 0) < 0} class:behind={isGap && (gap?.points ?? 0) > 0} class:leads>
      {#if showLabel}<span class="label" style:font-size="{labelPx}px">{statLabel}</span>{/if}
      <b class="value" style:font-size="{valuePx}px" style:color={(p.color as string | undefined) ?? null}>
        {#if field === "score" && view}<Num value={view.score} />{:else}{statValue}{/if}
      </b>
    </div>
  {:else if el.type === "name"}
    <div class="{box} row name" class:station={p.show === "station"}>
      {#if p.show_rank && view?.rank}<span class="rank" class:leader={view.rank === 1}>{view.rank}</span>{/if}
      <span class="nick" style:font-size="{nickPx}px">{name}</span>
    </div>
  {:else if el.type === "hearts"}
    {#if hearts}
      <div class="row hearts-row"><Hearts current={hearts.current} max={hearts.max} size={heartPixel(hearts.max, el.w, el.h)} align={align === "right" ? "right" : "left"} /></div>
    {/if}
  {:else if el.type === "nametag"}
    <div class="{box} col nametag" class:won={view?.match_result === "won"} class:lost={view?.match_result === "lost"}>
      <span class="nick" style:font-size="{nickPx}px">{name}</span>
      {#if hearts}
        <span class="row">
          <Hearts current={hearts.current} max={hearts.max} size={heartPx} />
          {#if view?.match_result}<span class="result {view.match_result}">{text(lang, view.match_result === "won" ? "winner" : "eliminated")}</span>{/if}
        </span>
      {:else if reserveRows}
        <span class="row keep" style:height="{heartPx * 10}px"></span>
      {/if}
      {#if showRound}<span class="small">{roundText}</span>{/if}
    </div>
  {:else if el.type === "camera"}
    <Camera width={el.w} height={el.h} framed={p.framed !== false} />
  {:else if el.type === "versus" && pair && views[pair[0]] && views[pair[1]]}
    <div class="fit-versus" style:--w="{el.w}px">
      <Versus a={views[pair[0]]!} b={views[pair[1]]!} {lang} />
    </div>
  {:else if el.type === "diff_graph" && pair}
    <div class="{box} graph">
      <DiffGraph a={scene.history[String(pair[0])]} b={scene.history[String(pair[1])]} width={Math.max(10, el.w - 12)} height={Math.max(10, el.h - 12)} />
    </div>
  {:else if el.type === "lead_bar" && pair && views[pair[0]] && views[pair[1]]}
    <div class="{box} pull">
      <LeadBar a={views[pair[0]]!} b={views[pair[1]]!} width={el.w - 16} height={el.h - 16} showValue={p.show_value !== false} flip={!!p.flip}
        {nes}
        colorMode={p.color_mode}
        colors={{ lead: p.color_lead as string | undefined, behind: p.color_behind as string | undefined, neutral: p.color_neutral as string | undefined }}
      />
    </div>
  {:else if el.type === "title"}
    <div class="{box} row title"><span style:font-size="{sized(titleText.length, titleText.length, el.w - 24, el.h, 0.5)}px">{titleText}</span></div>
  {:else if el.type === "round"}
    <div class="{box} row round"><span style:font-size="{sized(Math.max(10, roundText.length), roundText.length, el.w - 24, el.h, 0.45)}px">{roundText}</span></div>
  {:else if el.type === "text"}
    <div class="row free" style:font-size="{nes ? Math.max(8, Math.floor(Number(p.size ?? 24) / 8) * 8) : Number(p.size ?? 24)}px" style:color={(p.color as string | undefined) ?? tone}>
      {String(p.text ?? "")}
    </div>
  {:else if el.type === "frame"}
    <div class={box} style:border-color={tone}></div>
  {:else if el.type === "image" && typeof p.image === "string"}
    <img
      class="pic"
      src="/overlay-images/{p.image}"
      alt=""
      draggable="false"
      style:object-fit={p.fit === "cover" ? "cover" : p.fit === "stretch" ? "fill" : "contain"}
      style:opacity={typeof p.opacity === "number" ? p.opacity / 100 : null}
      style:border-radius={p.radius ? `${p.radius}px` : null}
    />
  {:else if el.type === "ranking"}
    <div class="rank-list" class:column={p.direction === "column"} style:font-size="{rankPx}px">
      {#each ranked as v, i (v.slot)}
        <span class="entry f-{frame === "nes" ? "entry" : frame} {v.outcome ?? ''}"><b>{i + 1}.</b> {v.name ?? `Slot ${v.slot + 1}`} {#if showPoints}<span class="pts">{fmt(v.score)}</span>{/if}</span>
      {/each}
    </div>
  {/if}
</div>

<style>
  .w {
    position: absolute;
    inset: 0;
    display: flex;
    min-width: 0;
    min-height: 0;
    overflow: hidden;
    color: var(--text);
  }
  .wbox {
    flex: 1;
    min-width: 0;
    min-height: 0;
    background: var(--panel);
    border: 2px solid var(--frame);
    border-radius: 8px;
    padding: 6px 10px;
    box-sizing: border-box;
    overflow: hidden;
  }
  .col {
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 4px;
  }
  .row {
    display: flex;
    align-items: center;
    gap: 10px;
    flex: 1;
    min-width: 0;
  }
  .center {
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .fitbox {
    flex: none;
    transform-origin: center;
  }
  .a-center .col,
  .a-center .row {
    align-items: center;
    justify-content: center;
    text-align: center;
  }
  .a-right .col {
    align-items: flex-end;
    text-align: right;
  }
  .a-right .row {
    justify-content: flex-end;
  }
  .nametag,
  .next-box {
    align-items: center;
    text-align: center;
  }
  .label {
    color: var(--muted);
    letter-spacing: 1px;
    line-height: 1;
    white-space: nowrap;
  }
  .nes .label {
    color: var(--text);
    letter-spacing: 0;
  }
  .value {
    font-weight: 400;
    line-height: 1.05;
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }
  .ahead .value {
    color: var(--good);
  }
  .behind .value {
    color: var(--bad);
  }
  .leads .value {
    color: var(--good);
  }
  .station .nick {
    color: var(--muted);
  }
  .wbox.pull {
    display: flex;
    padding: 4px;
  }
  .nick {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    line-height: 1.1;
  }
  /* Name tag rows take their own height; the name gets the rest. */
  .nametag > .row {
    flex: none;
  }
  .lost .nick {
    opacity: 0.55;
  }
  .won {
    border-color: var(--accent);
  }
  .rank {
    display: grid;
    place-items: center;
    min-width: 1.6em;
    padding: 2px 6px;
    background: var(--frame);
    color: #000;
    border-radius: 4px;
  }
  .rank.leader {
    background: var(--accent);
  }
  .result {
    font-size: 14px;
    padding: 3px 6px;
    color: #000;
    background: var(--accent);
  }
  .result.lost {
    background: var(--bad);
    color: #fff;
  }
  .small {
    font-size: 14px;
    color: var(--muted);
  }
  /* A reserved row (stable size): takes its room, shows nothing. */
  .keep {
    visibility: hidden;
    flex: none;
  }
  .title span {
    color: var(--accent);
    white-space: nowrap;
  }
  .round span {
    white-space: nowrap;
  }
  .row.title,
  .row.round {
    justify-content: center;
  }
  .free {
    white-space: pre-wrap;
    line-height: 1.2;
    align-items: flex-start;
  }
  .a-center .free {
    justify-content: center;
    text-align: center;
  }
  .a-right .free {
    justify-content: flex-end;
    text-align: right;
  }
  .wbox.f-panel {
    border-width: 1px;
  }
  /* No box at all: the value sits inside a frame element. */
  .wbox.f-none {
    background: none;
    border: 0;
    box-shadow: none;
    padding: 0 2px;
  }
  .graph {
    padding: 4px;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  /* The box is the frame; the graph's own frame (built-in layouts) would double it. */
  .graph :global(svg) {
    border: 0;
    border-radius: 0;
    background: none;
  }
  .fit-versus {
    width: var(--w);
  }
  .fit-versus :global(.versus) {
    height: 100%;
    box-sizing: border-box;
  }
  .hearts-row {
    justify-content: flex-start;
  }
  .pic {
    width: 100%;
    height: 100%;
  }
  .rank-list {
    flex: 1;
    display: flex;
    justify-content: center;
    align-items: center;
    gap: 14px;
    min-width: 0;
    padding: 4px 10px;
  }
  .a-left .rank-list {
    justify-content: flex-start;
  }
  .a-right .rank-list {
    justify-content: flex-end;
  }
  .rank-list.column {
    flex-direction: column;
    align-items: stretch;
    gap: 8px;
  }
  .entry {
    padding: 6px 16px;
    background: var(--panel);
    border: 2px solid var(--frame);
    border-radius: 8px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .entry.f-panel {
    border-width: 1px;
  }
  .entry.f-none {
    background: none;
    border-color: transparent;
  }
  .entry.advanced,
  .entry.winner {
    border-color: var(--good);
  }
  .entry.eliminated {
    border-color: var(--bad);
    opacity: 0.7;
  }
  .pts {
    color: var(--muted);
    margin-left: 6px;
  }
  .a-center .hearts-row {
    justify-content: center;
  }
  .a-right .hearts-row {
    justify-content: flex-end;
  }
</style>
