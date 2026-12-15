<script lang="ts">
  // Hearts of the matches a scene shows: big − / + per player, undo per match,
  // and which match each pair plays. Knows nothing about rounds.
  import { api } from "../../lib/api";
  import { changeHeart } from "../../lib/hearts";
  import { t } from "../../lib/i18n.svelte";
  import type { MatchOption, SceneState, SlotState } from "../../lib/obs";
  import type { LayoutInfo, SceneRow } from "../../lib/studio";
  import { toasts } from "../../lib/toast.svelte";
  import Hearts from "../Hearts.svelte";

  interface Props {
    scene: SceneRow;
    layout: LayoutInfo | undefined;
    live: SceneState | undefined;
    matches: MatchOption[];
    refresh: () => Promise<void>;
  }
  let { scene, layout, live, matches, refresh }: Props = $props();
  let busy = $state(false);

  /** The player of the match; an idle slot only knows its station's name. */
  function nameOf(matchId: string | undefined, st: SlotState | undefined): string {
    const player = matches.find((m) => m.match_id === matchId)?.players.find((p) => p.id === st?.player_id);
    return player?.nickname ?? st?.name ?? "–";
  }

  async function run(fn: () => Promise<unknown>): Promise<void> {
    if (busy) return;
    busy = true;
    try {
      await fn();
      await refresh();
    } catch (e) {
      toasts.error(e);
    } finally {
      busy = false;
    }
  }

  function heart(matchId: string, st: SlotState, action: "lose" | "gain"): void {
    const id = st.player_id;
    if (id === undefined || id === null) return;
    void run(() => changeHeart(matchId, id, nameOf(matchId, st), action, refresh));
  }
  function undo(slot: number): void {
    void run(async () => {
      await api(`/api/control/scenes/${encodeURIComponent(scene.slug)}/slots/${slot}/lives/undo`, { method: "POST" });
      toasts.ok(t("hearts.undone"));
    });
  }
  function bind(pair: number, matchId: string): void {
    void run(() => api(`/api/scenes/${scene.id}/pairs/${pair}/match`, { method: "PUT", body: { match_id: matchId || null } }));
  }
</script>

{#if live?.scene.qualifying}
  <p class="muted small">{t("obs.hearts_quali")}</p>
{:else if !layout?.pairs.length}
  <p class="muted small">{t("obs.hearts_no_pairs")}</p>
{:else}
  {#each layout.pairs as pair, index (index)}
    {@const bound = live?.matches?.find((m) => m.pair === index)}
    <div class="match">
      {#each pair as slot (slot)}
        {@const st = live?.slots.find((s) => s.slot === slot)}
        <div class="player" class:out={st?.match_result === "lost"}>
          <strong>{nameOf(bound?.match_id, st)}</strong>
          {#if bound && st?.lives}
            <Hearts
              current={st.lives.current ?? 0}
              max={st.lives.max}
              name={nameOf(bound.match_id, st)}
              size={22}
              disabled={busy}
              onlose={() => heart(bound.match_id, st, "lose")}
              ongain={() => heart(bound.match_id, st, "gain")}
            />
          {/if}
        </div>
      {/each}
      <div class="foot">
        <select
          aria-label={t("scenes.match_for", { a: pair[0] + 1, b: pair[1] + 1 })}
          value={bound?.match_id ?? ""}
          disabled={busy}
          onchange={(e) => bind(index, e.currentTarget.value)}
        >
          <option value="">{t("scenes.match_none")}</option>
          {#each matches.filter((m) => m.winner_id === null || m.match_id === bound?.match_id) as m (m.match_id)}
            <option value={m.match_id}>{m.round_name}: {m.players.map((p) => p.nickname).join(" vs ")}</option>
          {/each}
        </select>
        <button disabled={busy || !bound} onclick={() => undo(pair[0])}>↶ {t("common.undo")}</button>
      </div>
    </div>
  {/each}
{/if}

<style>
  .match {
    display: grid;
    gap: 8px;
  }
  .match + .match {
    margin-top: 10px;
    padding-top: 10px;
    border-top: 1px solid var(--line);
  }
  .player {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 4px 8px;
  }
  .player strong {
    font-size: 16px;
    overflow-wrap: anywhere;
  }
  .player.out strong {
    opacity: 0.55;
  }
  .player :global(.mini) {
    min-width: 44px;
    min-height: 38px;
    font-size: 20px;
  }
  .foot {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .foot select {
    flex: 1 1 140px;
    min-width: 0;
  }
</style>
