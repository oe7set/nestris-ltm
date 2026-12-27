<script lang="ts">
  // Control room, by station: who plays where against whom, the hearts, the
  // next round, and which matches are left. Scenes are the studio's job and
  // showing them is OBS's; here a round is started for two stations and the
  // server moves on every scene that shows them.
  import { onMount } from "svelte";
  import Modal from "../components/Modal.svelte";
  import PhaseBanner from "../components/PhaseBanner.svelte";
  import PlayerPicker from "../components/PlayerPicker.svelte";
  import MatchList from "../components/regie/MatchList.svelte";
  import StationCard from "../components/regie/StationCard.svelte";
  import { api } from "../lib/api";
  import { changeHeart } from "../lib/hearts";
  import { t, tDynamic } from "../lib/i18n.svelte";
  import { live } from "../lib/live.svelte";
  import { poll } from "../lib/poll";
  import { stationRows, type RegieMatch, type RegieState, type RegieStation } from "../lib/regie";
  import { router } from "../lib/router.svelte";
  import { toasts } from "../lib/toast.svelte";

  let view = $state.raw<RegieState | null>(null);
  let busy = $state(false);

  async function load(): Promise<void> {
    try {
      view = await api<RegieState>("/api/regie");
    } catch {
      // server or database away: the bell and the banner say so
    }
  }

  async function run(fn: () => Promise<unknown>, message?: string): Promise<void> {
    if (busy) return;
    busy = true;
    try {
      await fn();
      if (message) toasts.ok(message);
    } catch (e) {
      toasts.error(e);
    } finally {
      busy = false;
      await load();
    }
  }

  const rows = $derived(stationRows(view?.stations ?? []));
  const pairs = $derived(rows.filter((r) => r.length === 2 && !r[0]!.round_blocked));

  const url = (s: RegieStation, what: string): string => `/api/regie/stations/${encodeURIComponent(s.id)}/${what}`;
  const pairBody = (s: RegieStation): { opponent_station_id: string | null } => ({ opponent_station_id: s.partner_station_id });

  function newRound(s: RegieStation): void {
    void run(() => api(url(s, "round"), { method: "POST", body: pairBody(s) }), t("scenes.round_started"));
  }
  function reset(s: RegieStation): void {
    void run(() => api(url(s, "reset"), { method: "POST", body: pairBody(s) }), t("regie.reset_done", { station: s.name }));
  }
  function heart(s: RegieStation, action: "lose" | "gain"): void {
    const { match, player } = s;
    if (!match || player?.id == null) return;
    const playerId = player.id;
    void run(() => changeHeart(match.match_id, playerId, player.name ?? "–", action, load));
  }
  function bind(s: RegieStation, matchId: string | null): void {
    void run(() => api(url(s, "match"), { method: "PUT", body: { ...pairBody(s), match_id: matchId } }), t("scenes.match_saved"));
  }

  // ---- put a match on two stations by hand
  let placing = $state.raw<RegieMatch | null>(null);
  function place(s: RegieStation): void {
    const match = placing;
    placing = null;
    if (match) bind(s, match.match_id);
  }

  // ---- the game on a station: open it, or (re)assign its player
  interface GameRef {
    id: number;
    player_id: number | null;
    player_nickname: string | null;
  }
  let assigning = $state.raw<{ station: RegieStation; game: GameRef } | null>(null);
  let assignTo = $state<number | null>(null);

  async function gameOf(s: RegieStation): Promise<GameRef | null> {
    if (!s.game_external_id) return null;
    try {
      return await api<GameRef>(`/api/games/external/${encodeURIComponent(s.game_external_id)}`);
    } catch (e) {
      toasts.error(e);
      return null;
    }
  }
  async function openGame(s: RegieStation): Promise<void> {
    const game = await gameOf(s);
    if (game) router.go(`/games/${game.id}`);
  }
  async function startAssign(s: RegieStation): Promise<void> {
    const game = await gameOf(s);
    if (!game) return;
    assignTo = game.player_id;
    assigning = { station: s, game };
  }
  function saveAssign(): void {
    const target = assigning;
    if (!target || assignTo === null) return;
    assigning = null;
    void run(
      () => api("/api/games/bulk", { method: "POST", body: { ids: [target.game.id], action: "assign", player_id: assignTo } }),
      t("regie.assigned"),
    );
  }

  // ---- a player on a station without a card
  let entering = $state.raw<RegieStation | null>(null);
  function enter(who: { player_id: number } | { nickname: string }, name: string): void {
    const s = entering;
    entering = null;
    if (s) void run(() => api(url(s, "player"), { method: "PUT", body: who }), t("regie.player_entered", { name, station: s.name }));
  }
  function clearPlayer(s: RegieStation): void {
    void run(() => api(url(s, "player"), { method: "DELETE" }), t("regie.player_cleared", { station: s.name }));
  }

  onMount(() => {
    const release = live.acquire();
    void load();
    const stop = poll(load, 1500);
    return () => {
      stop();
      release();
    };
  });
</script>

{#snippet card(s: RegieStation, paired: boolean)}
  <StationCard
    station={s}
    frame={live.stations[s.id]?.live ?? null}
    {busy}
    {paired}
    onheart={(action) => heart(s, action)}
    onreset={() => reset(s)}
    onopen={() => openGame(s)}
    onassign={() => startAssign(s)}
    onunbind={() => bind(s, null)}
    onplayer={() => (entering = s)}
    onclearplayer={() => clearPlayer(s)}
  />
{/snippet}

<h1>{t("regie.title")}</h1>
<PhaseBanner onchange={() => void load()} />

{#if view}
  {#if view.seeded && view.progress.total}
    <div class="progress">
      <strong>{t("regie.progress", { done: view.progress.done, total: view.progress.total })}</strong>
      <progress value={view.progress.done} max={view.progress.total} aria-label={t("regie.progress", { done: view.progress.done, total: view.progress.total })}></progress>
    </div>
  {/if}

  <div class="page" class:quali={!view.seeded}>
    <div class="stations">
      {#if !view.stations.length}<p class="panel muted">{t("regie.no_stations")}</p>{/if}
      {#if !view.seeded}
        <div class="grid">
          {#each view.stations as s (s.id)}{@render card(s, false)}{/each}
        </div>
      {:else}
        {#each rows as row (row[0]!.id)}
          {@const a = row[0]!}
          {@const b = row[1]}
          <section class="pair" class:alone={!b} aria-label={row.map((s) => s.name).join(" – ")}>
            {@render card(a, !!b)}
            <div class="middle">
              {#if b}
                {#if a.match}<span class="muted small">{a.match.round_name}</span>{/if}
                <span class="versus">VS</span>
              {/if}
              {#if a.round !== null}<span class="badge">{t("scenes.round")} {a.round}</span>{/if}
              <button
                class="primary"
                disabled={busy || !!a.round_blocked}
                title={a.round_blocked ? tDynamic(`regie.blocked_${a.round_blocked}`, "") : t("regie.round_scenes", { scenes: a.scenes.join(", ") })}
                onclick={() => newRound(a)}>{t("scenes.new_round")}</button
              >
              {#if a.round_blocked}<span class="muted small why">{tDynamic(`regie.blocked_${a.round_blocked}`, "")}</span>{/if}
            </div>
            {#if b}{@render card(b, true)}{/if}
          </section>
        {/each}
      {/if}
    </div>

    {#if view.seeded}
      <MatchList matches={view.matches} onplace={pairs.length ? (m) => (placing = m) : null} />
    {:else}
      <p class="panel muted hint">{t("regie.quali_no_matches")}</p>
    {/if}
  </div>
{:else}
  <p class="muted">{t("common.loading")}</p>
{/if}

{#if placing}
  <Modal title={t("regie.place_title", { match: placing.players.map((p) => p.nickname).join(" vs ") })} onclose={() => (placing = null)}>
    <p class="muted small">{t("regie.place_hint")}</p>
    <div class="choices">
      {#each pairs as [a, b] (a!.id)}
        <button onclick={() => place(a!)}>
          <strong>{a!.name} – {b!.name}</strong>
          <span class="muted small">{a!.player?.name ?? t("regie.nobody")} / {b!.player?.name ?? t("regie.nobody")}</span>
        </button>
      {/each}
    </div>
  </Modal>
{/if}

{#if entering}
  <Modal title={t("regie.enter_title", { station: entering.name })} onclose={() => (entering = null)}>
    <p class="muted small">{t("regie.enter_hint")}</p>
    <div class="enter">
      <PlayerPicker value={null} autofocus onselect={(p) => enter({ player_id: p.id }, p.nickname)} oncreate={(nickname) => enter({ nickname }, nickname)} />
    </div>
  </Modal>
{/if}

{#if assigning}
  <Modal title={t("regie.assign_title", { station: assigning.station.name })} onclose={() => (assigning = null)}>
    <p class="muted small">{t("regie.assign_current", { name: assigning.game.player_nickname ?? t("games.unassigned") })}</p>
    <PlayerPicker value={assignTo} autofocus initialLabel={assigning.game.player_nickname} onselect={(p) => (assignTo = p.id)} />
    {#snippet footer()}
      <button onclick={() => (assigning = null)}>{t("common.cancel")}</button>
      <button class="primary" disabled={assignTo === null || assignTo === assigning?.game.player_id} onclick={saveAssign}>
        {t("bulk.assign")}
      </button>
    {/snippet}
  </Modal>
{/if}

<style>
  h1 {
    margin-bottom: 8px;
  }
  .progress {
    display: flex;
    align-items: center;
    gap: 14px;
    margin-bottom: 14px;
  }
  progress {
    flex: 1;
    height: 8px;
    accent-color: var(--accent);
  }
  .page {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(280px, 340px);
    gap: 16px;
    align-items: start;
  }
  .page.quali {
    grid-template-columns: 1fr;
  }
  .stations {
    display: grid;
    gap: 14px;
  }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 14px;
  }
  .pair {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 150px minmax(0, 1fr);
    gap: 12px;
    align-items: stretch;
  }
  .middle {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 8px;
    text-align: center;
  }
  .versus {
    font-size: 22px;
    font-weight: 800;
    color: var(--accent);
  }
  /* Room for the list of names inside the dialog. */
  .enter {
    min-height: 320px;
  }
  .choices {
    display: grid;
    gap: 8px;
  }
  .choices button {
    display: grid;
    gap: 2px;
    text-align: left;
  }
  @media (max-width: 1100px) {
    .page {
      grid-template-columns: 1fr;
    }
  }
  @media (max-width: 700px) {
    .pair {
      grid-template-columns: 1fr;
    }
  }
</style>
