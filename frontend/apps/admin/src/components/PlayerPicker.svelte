<script lang="ts">
  // Search-as-you-type selection of a player (combobox: arrow keys, Enter,
  // Escape; mouse and touch work as well).
  import { api } from "../lib/api";
  import { t } from "../lib/i18n.svelte";
  import type { Page, Player } from "../lib/types";

  interface Props {
    value: number | null;
    initialLabel?: string | null;
    excludeId?: number;
    onselect: (player: Player) => void;
    /** Offers "create new player <name>" for a name nobody has yet. */
    oncreate?: (nickname: string) => void;
    /** Focused when its dialog opens: type the name right away. */
    autofocus?: boolean;
    /** Visible label (default: the search hint is the accessible name). */
    label?: string;
  }
  let { value, initialLabel = null, excludeId, onselect, oncreate, autofocus = false, label: fieldLabel }: Props = $props();

  const listId = `picker-${Math.random().toString(36).slice(2, 8)}`;

  let query = $state("");
  let results = $state<Player[]>([]);
  let open = $state(false);
  let loading = $state(false);
  let failed = $state(false);
  let active = $state(-1);
  let chosen = $state<string | null>(null);
  let timer: ReturnType<typeof setTimeout> | undefined;
  let seq = 0;

  const shown = $derived(chosen ?? initialLabel);

  const typed = $derived(query.trim().replace(/\s+/g, " ").slice(0, 64));
  /** The options: the players found, then "create". */
  const canCreate = $derived(
    !!oncreate && !!typed && !loading && !failed && !results.some((p) => p.nickname.toLowerCase() === typed.toLowerCase()),
  );
  const count = $derived(results.length + (canCreate ? 1 : 0));

  function search(): void {
    active = -1; // Enter must not pick from the results of the last search
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const mine = ++seq;
      loading = true;
      failed = false;
      try {
        const page = await api<Page<Player>>("/api/players", { query: { q: query, limit: 12 } });
        if (mine !== seq) return; // a newer search is on its way
        results = page.items.filter((p) => p.id !== excludeId);
      } catch {
        if (mine !== seq) return;
        results = [];
        failed = true;
      } finally {
        if (mine === seq) loading = false;
      }
      active = count ? 0 : -1;
      open = true;
    }, 200);
  }

  function choose(player: Player): void {
    chosen = player.nickname;
    query = "";
    open = false;
    active = -1;
    onselect(player);
  }

  function create(): void {
    const name = typed;
    chosen = name;
    query = "";
    open = false;
    active = -1;
    oncreate?.(name);
  }

  function onkeydown(e: KeyboardEvent): void {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (!open) search();
      else if (count) active = (active + 1) % count;
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (count) active = (active - 1 + count) % count;
    } else if (e.key === "Enter") {
      if (open && active >= 0 && results[active]) {
        e.preventDefault();
        choose(results[active]!);
      } else if (open && canCreate && active === results.length) {
        e.preventDefault();
        create();
      }
    } else if (e.key === "Escape" && open) {
      // Close the list, not the dialog around the picker.
      e.preventDefault();
      e.stopPropagation();
      open = false;
    }
  }
</script>

<div class="picker">
  {#if value !== null && shown}
    <div class="current">{shown}</div>
  {/if}
  <!-- svelte-ignore a11y_autofocus -->
    <input
    {autofocus}
    type="search"
    role="combobox"
    aria-label={fieldLabel ?? t("game.player_search")}
    aria-expanded={open}
    aria-controls={listId}
    aria-autocomplete="list"
    aria-activedescendant={open && active >= 0 ? `${listId}-${active}` : undefined}
    placeholder={t("game.player_search")}
    autocomplete="off"
    bind:value={query}
    oninput={search}
    onfocus={search}
    {onkeydown}
    onblur={() => setTimeout(() => (open = false), 150)}
  />
  {#if open}
    <ul id={listId} role="listbox">
      {#each results as player, i (player.id)}
        <li id={`${listId}-${i}`} role="option" aria-selected={i === active}>
          <button
            type="button"
            class="link"
            class:active={i === active}
            tabindex="-1"
            onmousedown={(e) => {
              e.preventDefault();
              choose(player);
            }}
          >
            {player.nickname}
            {#if player.first_name || player.last_name}
              <span class="muted small">{player.first_name ?? ""} {player.last_name ?? ""}</span>
            {/if}
          </button>
        </li>
      {:else}
        {#if !canCreate}<li class="empty muted small">
          {loading ? t("common.loading") : failed ? t("picker.failed") : t("picker.none")}
        </li>{/if}
      {/each}
      {#if canCreate}
        <li id={`${listId}-${results.length}`} role="option" aria-selected={active === results.length}>
          <button
            type="button"
            class="link create"
            class:active={active === results.length}
            tabindex="-1"
            onmousedown={(e) => {
              e.preventDefault();
              create();
            }}>{t("picker.create", { name: typed })}</button
          >
        </li>
      {/if}
    </ul>
  {/if}
</div>

<style>
  .picker {
    position: relative;
    display: grid;
    gap: 6px;
  }
  .current {
    font-weight: 600;
  }
  ul {
    position: absolute;
    top: 100%;
    left: 0;
    right: 0;
    z-index: 10;
    margin: 4px 0 0;
    padding: 4px 0;
    list-style: none;
    background: var(--panel-2);
    border: 1px solid var(--line);
    border-radius: 8px;
    max-height: 260px;
    overflow: auto;
  }
  li button {
    width: 100%;
    text-align: left;
    padding: 8px 12px;
    color: var(--text);
    display: flex;
    gap: 8px;
  }
  li button:hover,
  li button.active {
    background: var(--panel);
  }
  li.empty {
    padding: 8px 12px;
  }
</style>
