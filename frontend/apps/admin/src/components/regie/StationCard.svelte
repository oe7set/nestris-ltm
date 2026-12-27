<script lang="ts">
  // One station of the control room: who plays, the live game, against whom,
  // the hearts.
  import { num } from "../../lib/format";
  import { i18n, t } from "../../lib/i18n.svelte";
  import type { LiveFrame } from "../../lib/live.svelte";
  import type { RegieStation } from "../../lib/regie";
  import Hearts from "../Hearts.svelte";

  interface Props {
    station: RegieStation;
    frame: LiveFrame | null;
    busy: boolean;
    /** Shown in a pair: the opponent is the card beside it. */
    paired: boolean;
    onheart: (action: "lose" | "gain") => void;
    onreset: () => void;
    onopen: () => void;
    onassign: () => void;
    onunbind: () => void;
    /** Put a player here by hand (no card on the reader). */
    onplayer: () => void;
    onclearplayer: () => void;
  }
  let { station: s, frame, busy, paired, onheart, onreset, onopen, onassign, onunbind, onplayer, onclearplayer }: Props = $props();

  let menu = $state(false);
  let root: HTMLElement;

  const health = $derived.by((): { cls: string; text: string } => {
    if (!s.online) return { cls: "bad", text: t("regie.station_offline") };
    if (s.stale) return { cls: "warn", text: t("regie.station_silent") };
    if (s.playing) return { cls: "ok", text: t("regie.playing") };
    if (!s.card_present) return { cls: "", text: t("regie.no_card") };
    return { cls: "ok", text: t("regie.station_ok") };
  });

  // A card with a name says who plays; a blank one leaves room for an entry.
  const canEnter = $derived(!s.card_named);

  function pick(action: () => void): void {
    menu = false;
    action();
  }
</script>

<svelte:window onclick={(e) => { if (menu && !root.contains(e.target as Node)) menu = false; }} onkeydown={(e) => { if (e.key === "Escape") menu = false; }} />

<article class="panel card" class:playing={s.playing} class:off={!s.online} bind:this={root} aria-label={s.name}>
  <header class="row">
    <strong>{s.name}</strong>
    <span class="health small"><span class="dot {health.cls}"></span>{health.text}</span>
    <span class="spacer"></span>
    <div class="menu">
      <button class="more" aria-haspopup="menu" aria-expanded={menu} aria-label={t("regie.more", { station: s.name })} onclick={() => (menu = !menu)}>⋯</button>
      {#if menu}
        <div class="menu-list" role="menu">
          <button role="menuitem" disabled={busy || !!s.round_blocked} onclick={() => pick(onreset)}>{t("scenes.reset_slot")}</button>
          <button role="menuitem" disabled={!s.game_external_id} onclick={() => pick(onopen)}>{t("regie.open_game")}</button>
          <button role="menuitem" disabled={!s.game_external_id} onclick={() => pick(onassign)}>{t("regie.assign_player")}</button>
          {#if s.manual_match}<button role="menuitem" disabled={busy} onclick={() => pick(onunbind)}>{t("regie.unbind")}</button>{/if}
        </div>
      {/if}
    </div>
  </header>

  <div class="row who">
    <div class="name" class:nobody={!s.player?.name} title={s.player?.name}>{s.player?.name ?? t("regie.nobody")}</div>
    {#if s.manual_player}
      <span class="badge" title={t("regie.by_hand_hint")}>{t("regie.by_hand")}</span>
      <button class="small" disabled={busy} onclick={onplayer}>{t("regie.change_player")}</button>
      <button class="small" disabled={busy} aria-label={t("regie.clear_player", { station: s.name })} title={t("regie.clear_player", { station: s.name })} onclick={onclearplayer}>✕</button>
    {:else if canEnter}
      <button class="small" disabled={busy} onclick={onplayer}>{t("regie.enter_player")}</button>
    {/if}
  </div>
  {#if s.other_card}<p class="small warn-text">{t("regie.other_card", { name: s.other_card })}</p>{/if}

  <dl class:idle={!s.playing}>
    <div><dt>Score</dt><dd class="score">{frame?.score != null ? num(frame.score, i18n.locale) : "–"}</dd></div>
    <div><dt>Level</dt><dd>{frame?.level ?? "–"}</dd></div>
    <div><dt>Lines</dt><dd>{frame?.lines ?? "–"}</dd></div>
  </dl>

  {#if s.match}
    <div class="row foot">
      {#if s.match.lives !== null}
        <Hearts current={s.match.lives} max={s.match.max_lives} name={s.player?.name ?? "–"} size={22} disabled={busy} onlose={() => onheart("lose")} ongain={() => onheart("gain")} />
      {/if}
      {#if s.match.result}<span class="badge {s.match.result === 'won' ? 'ok' : 'bad'}">{t(s.match.result === "won" ? "regie.won" : "regie.lost")}</span>{/if}
    </div>
  {/if}
  {#if s.opponent}
    <p class="vs small" class:muted={paired}>
      {t("regie.against")} <strong>{s.opponent.name}</strong>
      · {s.opponent.station_name ?? t("regie.not_there")}
    </p>
  {/if}
</article>

<style>
  .card {
    display: grid;
    gap: 8px;
    align-content: start;
    min-width: 0;
  }
  .card.playing {
    border-color: var(--good, #58d854);
  }
  .card.off {
    opacity: 0.7;
  }
  header {
    gap: 10px;
  }
  .health {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    color: var(--muted);
  }
  .name {
    font-size: 26px;
    font-weight: 700;
    line-height: 1.15;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .who {
    gap: 8px;
  }
  .who button {
    flex: none;
    padding: 3px 9px;
  }
  .nobody {
    color: var(--muted);
    font-weight: 400;
  }
  dl {
    display: flex;
    gap: 20px;
    margin: 0;
  }
  dl.idle {
    opacity: 0.55;
  }
  dt {
    font-size: 12px;
    color: var(--muted);
  }
  dd {
    margin: 0;
    font-size: 18px;
    font-variant-numeric: tabular-nums;
  }
  .score {
    min-width: 6ch;
    font-weight: 600;
  }
  .foot {
    gap: 10px;
    flex-wrap: wrap;
  }
  p {
    margin: 0;
  }
  .warn-text {
    color: var(--warn, #f8b800);
  }
  .menu {
    position: relative;
  }
  .more {
    padding: 2px 10px;
  }
  .menu-list {
    position: absolute;
    right: 0;
    top: calc(100% + 4px);
    z-index: 20;
    display: grid;
    min-width: 230px;
    padding: 4px;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 8px;
    box-shadow: 0 8px 24px rgb(0 0 0 / 0.4);
  }
  .menu-list button {
    text-align: left;
    border: 0;
    background: none;
    padding: 8px 10px;
  }
  .menu-list button:hover:not(:disabled) {
    background: var(--panel-2);
  }
</style>
