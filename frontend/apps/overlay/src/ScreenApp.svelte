<script lang="ts">
  // /screen/start | break | end: full picture for OBS on the same 1920×1080
  // stage and in the same NES style as the scenes.
  import { onMount } from "svelte";
  import { fmt } from "./lib/format";
  import { look } from "./lib/look.svelte";
  import { clock, feed } from "./lib/screen.svelte";

  let { id }: { id: string } = $props();
  look.nes = true;
  let scale = $state(1);
  const data = $derived(feed.data);
  const de = $derived(data?.screen.lang !== "en");
  const left = $derived(data?.screen.ends_at ? Date.parse(data.screen.ends_at) - feed.now : null);
  // The same image at the same moment in every open copy of the page.
  const logo = $derived.by(() => {
    if (!data?.logos.length) return null;
    return data.logos[Math.floor(feed.now / (data.screen.logo_seconds * 1000)) % data.logos.length] ?? null;
  });
  const side = $derived(!!data && (data.highscore.length > 0 || data.next_match !== null));
  // The pixel font is as wide as it is high: fit the longest word on a line.
  const titleSize = $derived.by(() => {
    const longest = Math.max(1, ...(data?.screen.title ?? "").split(/\s+/).map((w) => w.length));
    return Math.floor(Math.min(112, (side ? 1000 : 1700) / longest) / 8) * 8;
  });

  onMount(() => {
    const fit = (): void => void (scale = Math.min(innerWidth / 1920, innerHeight / 1080));
    fit();
    addEventListener("resize", fit);
    const stop = feed.start(id);
    return () => {
      removeEventListener("resize", fit);
      stop();
    };
  });
</script>

<div class="stage nes" class:dark={data?.screen.background === "dark"} style:transform="scale({scale})">
  {#if data}
    <div class="page" class:side>
      <div class="main">
        {#if data.screen.title}<h1 style:font-size="{titleSize}px">{data.screen.title}</h1>{/if}
        {#if data.screen.subtitle}<p class="sub">{data.screen.subtitle}</p>{/if}
        {#if left !== null}
          <div class="frame count">
            {#if left > 0}
              {#if data.screen.countdown_label}<span>{data.screen.countdown_label}</span>{/if}
              <b>{clock(left)}</b>
            {:else}
              <span class="done">{data.screen.countdown_done || "0:00"}</span>
            {/if}
          </div>
        {/if}
        {#if logo}
          {#key logo}<img class="logo" src={logo} alt="" />{/key}
        {/if}
      </div>
      {#if side}
        <div class="aside">
          {#if data.next_match}
            <section class="frame">
              <h2>{de ? "NÄCHSTES MATCH" : "NEXT MATCH"}</h2>
              <p class="round">{data.next_match.round_name}</p>
              <p class="name">{data.next_match.players[0]}</p>
              <p class="vs">VS</p>
              <p class="name">{data.next_match.players[1]}</p>
            </section>
          {/if}
          {#if data.highscore.length}
            <section class="frame">
              <h2>HIGHSCORE</h2>
              <ol>
                {#each data.highscore as row (row.rank)}
                  <li><span class="rank">{row.rank}</span><span class="nick">{row.nickname}</span><b>{fmt(row.score)}</b></li>
                {/each}
              </ol>
            </section>
          {/if}
        </div>
      {/if}
    </div>
  {/if}
</div>

<style>
  .stage {
    position: absolute;
    left: 0;
    top: 0;
    width: 1920px;
    height: 1080px;
    transform-origin: 0 0;
    overflow: hidden;
    color: var(--text);
  }
  .page {
    position: absolute;
    inset: 54px 96px; /* inside the action-safe area */
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 60px;
    align-items: center;
  }
  .page.side {
    grid-template-columns: minmax(0, 1fr) 660px;
  }
  .main {
    display: grid;
    gap: 44px;
    justify-items: center;
    text-align: center;
  }
  h1 {
    margin: 0;
    font-weight: 400;
    line-height: 1.2;
    color: var(--accent);
    max-width: 100%;
  }
  .sub {
    margin: 0;
    font-size: 32px;
    line-height: 1.6;
  }
  .frame {
    background: #000;
    border: 4px solid var(--frame);
    box-shadow:
      inset 0 0 0 2px #000,
      inset 0 0 0 4px var(--nes-inner),
      0 0 0 2px #000;
    padding: 32px;
  }
  .count {
    display: grid;
    gap: 24px;
    justify-items: center;
    font-size: 32px;
  }
  .count b {
    font-size: 112px;
    font-weight: 400;
  }
  .count .done {
    color: var(--good);
    font-size: 40px;
    line-height: 1.4;
  }
  .logo {
    width: 760px;
    height: 260px;
    object-fit: contain;
    animation: appear 0.6s;
  }
  @keyframes appear {
    from {
      opacity: 0;
    }
  }
  .aside {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 36px;
  }
  h2 {
    margin: 0 0 24px;
    font-size: 24px;
    font-weight: 400;
    color: var(--nes-inner);
    text-align: center;
  }
  section p {
    margin: 0;
    text-align: center;
  }
  section .round {
    font-size: 16px;
    color: var(--muted);
    padding-bottom: 20px;
  }
  .name {
    font-size: 32px;
    line-height: 1.3;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  section .vs {
    font-size: 16px;
    padding: 14px 0;
    color: var(--accent);
  }
  ol {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 18px;
    font-size: 24px;
  }
  li {
    display: grid;
    grid-template-columns: 56px minmax(0, 1fr) auto;
    gap: 12px;
  }
  li b {
    font-weight: 400;
  }
  .rank {
    color: var(--accent);
  }
  .nick {
    line-height: 1.3;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
</style>
