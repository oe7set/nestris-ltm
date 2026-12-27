<script lang="ts">
  // Change the address /o/<slug> of a scene; former addresses keep working
  // until they are released here.
  import { untrack } from "svelte";
  import { api } from "../../lib/api";
  import { confirmAsync } from "../../lib/confirm.svelte";
  import { t } from "../../lib/i18n.svelte";
  import { isSlug, type SceneRow } from "../../lib/studio";
  import { toasts } from "../../lib/toast.svelte";
  import Modal from "../Modal.svelte";

  interface Props {
    scene: SceneRow;
    /** The other scenes, to say right away that an address is taken. */
    scenes: SceneRow[];
    onclose: () => void;
    onchanged: (change: { slug: string; aliases: string[] }) => void;
  }
  let { scene, scenes, onclose, onchanged }: Props = $props();

  let slug = $state(untrack(() => scene.slug));
  let aliases = $state.raw(untrack(() => scene.aliases));
  let busy = $state(false);

  const wanted = $derived(slug.trim().toLowerCase());
  const owner = $derived(scenes.find((s) => s.id !== scene.id && (s.slug === wanted || s.aliases.includes(wanted))));
  const problem = $derived(!isSlug(wanted) ? t("studio.url_invalid") : owner ? t("studio.url_taken", { name: owner.name }) : null);

  async function save(e: SubmitEvent): Promise<void> {
    e.preventDefault();
    if (busy || problem || wanted === scene.slug) return;
    busy = true;
    try {
      const out = await api<SceneRow>(`/api/scenes/${scene.id}/slug`, { method: "PATCH", body: { slug: wanted } });
      toasts.ok(t("studio.url_changed", { slug: out.slug }));
      onchanged({ slug: out.slug, aliases: out.aliases });
      onclose();
    } catch (err) {
      toasts.error(err);
    } finally {
      busy = false;
    }
  }

  async function release(alias: string): Promise<void> {
    const ok = await confirmAsync({
      title: t("studio.url_release_title", { slug: alias }),
      text: t("studio.url_release_text"),
      confirmLabel: t("studio.url_release"),
      danger: true,
    });
    if (!ok) return;
    try {
      const out = await api<{ aliases: string[] }>(`/api/scenes/${scene.id}/aliases/${encodeURIComponent(alias)}`, { method: "DELETE" });
      aliases = out.aliases;
      onchanged({ slug: scene.slug, aliases });
    } catch (err) {
      toasts.error(err);
    }
  }
</script>

<Modal title={t("studio.url_title", { name: scene.name })} {onclose}>
  <form id="scene-url" onsubmit={save}>
    <label class="field">
      {t("studio.obs_url")}
      <span class="address mono">
        <span class="muted">{location.origin}/o/</span>
        <!-- svelte-ignore a11y_autofocus -->
        <input bind:value={slug} maxlength="64" autofocus autocomplete="off" spellcheck="false" aria-invalid={!!problem} aria-describedby="scene-url-hint" />
      </span>
    </label>
    <p id="scene-url-hint" class="small" class:bad={!!problem} class:muted={!problem}>{problem ?? t("studio.url_hint")}</p>
  </form>
  {#if aliases.length}
    <h3>{t("studio.url_former")}</h3>
    <p class="muted small">{t("studio.url_former_hint")}</p>
    <ul>
      {#each aliases as alias (alias)}
        <li class="row">
          <code class="mono">/o/{alias}</code>
          <span class="spacer"></span>
          <button type="button" class="small" onclick={() => release(alias)}>{t("studio.url_release")}</button>
        </li>
      {/each}
    </ul>
  {/if}
  {#snippet footer()}
    <button onclick={onclose}>{t("common.cancel")}</button>
    <button class="primary" type="submit" form="scene-url" disabled={busy || !!problem || wanted === scene.slug}>{t("common.save")}</button>
  {/snippet}
</Modal>

<style>
  .address {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .address input {
    flex: 1;
    min-width: 8ch;
  }
  .bad {
    color: var(--bad, #f85149);
  }
  p {
    margin: 6px 0 0;
  }
  h3 {
    margin: 18px 0 0;
    font-size: 14px;
  }
  ul {
    display: grid;
    gap: 6px;
    margin: 8px 0 0;
    padding: 0;
    list-style: none;
  }
</style>
