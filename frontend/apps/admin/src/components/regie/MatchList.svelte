<script lang="ts">
  // The matches that are still to be played, running ones first, and who is
  // missing at a station. Finished ones are folded away.
  import { t, tDynamic } from "../../lib/i18n.svelte";
  import type { MatchStatus, RegieMatch } from "../../lib/regie";

  interface Props {
    matches: RegieMatch[];
    /** Put a match on stations by hand (null: no pair of stations to put it on). */
    onplace: ((match: RegieMatch) => void) | null;
  }
  let { matches, onplace }: Props = $props();

  let showDone = $state(false);
  const left = $derived(matches.filter((m) => m.status !== "done"));
  const done = $derived(matches.filter((m) => m.status === "done").sort((a, b) => a.round - b.round || a.number - b.number));

  const CLASS: Record<MatchStatus, string> = { running: "ok", ready: "accent", missing: "warn", open: "", waiting: "", done: "" };
  // "Final", but "Semifinals 2": a number only where the round has several matches.
  const label = (round: string, number: number): string =>
    matches.filter((m) => m.round_name === round).length > 1 ? `${round} ${number}` : round;
  const title = (m: RegieMatch): string => label(m.round_name, m.number);
  const feeder = (w: RegieMatch["waits_for"][number]): string =>
    t(w.take === "winner" ? "regie.winner_of" : "regie.loser_of", { match: label(w.round_name, w.number) });
</script>

<section class="panel list">
  <h2>{t("regie.left")} <span class="muted">({left.length})</span></h2>
  {#each left as m (m.match_id)}
    <div class="match" class:dim={m.status === "waiting"}>
      <div class="row top">
        <span class="muted small">{title(m)}</span>
        <span class="spacer"></span>
        <span class="badge {CLASS[m.status]}">{tDynamic(`regie.status_${m.status}`, m.status)}</span>
      </div>
      {#each m.players as p (p.id)}
        <div class="row player">
          <strong>{p.nickname}</strong>
          {#if m.status === "running" || m.status === "ready"}<span class="small hearts" aria-label={t("hearts.label", { n: p.lives ?? 0, max: m.max_lives })}>{"♥".repeat(p.lives ?? 0)}</span>{/if}
          <span class="spacer"></span>
          {#if m.status !== "waiting" || p.station_name}
            <span class="small" class:missing={!p.station_name && m.status === "missing"} class:muted={!!p.station_name || m.status !== "missing"}>{p.station_name ?? t("regie.not_there")}</span>
          {/if}
        </div>
      {/each}
      {#each m.waits_for as w (w.take + w.round_name + w.number)}<div class="muted small">{feeder(w)}</div>{/each}
      {#if onplace && (m.status === "missing" || m.status === "open")}
        <button class="link small" onclick={() => onplace?.(m)}>{t("regie.place")} …</button>
      {/if}
    </div>
  {:else}
    <p class="muted">{t("regie.all_done")}</p>
  {/each}

  {#if done.length}
    <button class="link small toggle" aria-expanded={showDone} onclick={() => (showDone = !showDone)}>{showDone ? "▾" : "▸"} {t("regie.finished", { n: done.length })}</button>
    {#if showDone}
      {#each done as m (m.match_id)}
        <div class="row small done">
          <span class="muted">{title(m)}</span>
          <span class="spacer"></span>
          {#each m.players as p, i (p.id)}{#if i}<span class="muted">vs</span>{/if}<span class:winner={p.id === m.winner_id} class:muted={p.id !== m.winner_id}>{p.nickname}</span>{/each}
        </div>
      {/each}
    {/if}
  {/if}
</section>

<style>
  .list {
    display: grid;
    gap: 10px;
    align-content: start;
  }
  h2 {
    margin: 0;
    font-size: 16px;
  }
  .match {
    display: grid;
    gap: 3px;
    padding: 8px 0;
    border-top: 1px solid var(--line);
  }
  .match.dim {
    opacity: 0.75;
  }
  .player {
    gap: 8px;
  }
  .hearts {
    color: #e5343a;
  }
  .missing {
    color: var(--warn, #f8b800);
  }
  .toggle,
  .match .link {
    justify-self: start;
  }
  .done {
    gap: 8px;
  }
  .winner {
    font-weight: 600;
  }
</style>
