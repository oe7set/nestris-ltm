<script lang="ts">
  // The pictures of the studio: pick one, upload new ones, delete unused ones.
  import { onMount } from "svelte";
  import { api, ApiError } from "../../lib/api";
  import { confirmAsync } from "../../lib/confirm.svelte";
  import { t } from "../../lib/i18n.svelte";
  import { IMAGE_TYPES, imageUrl, listImages, uploadImage, uploadProblem, type OverlayImage } from "../../lib/images";
  import { toasts } from "../../lib/toast.svelte";
  import Modal from "../Modal.svelte";

  let { onpick, onclose }: { onpick: (image: OverlayImage) => void; onclose: () => void } = $props();

  let images = $state.raw<OverlayImage[] | null>(null);
  let busy = $state(false);
  let over = $state(false);
  let input = $state<HTMLInputElement>();

  async function load(): Promise<void> {
    try {
      images = await listImages();
    } catch (e) {
      images ??= [];
      toasts.error(e);
    }
  }

  async function upload(files: File[]): Promise<void> {
    if (busy || !files.length) return;
    busy = true;
    for (const file of files) {
      try {
        await uploadImage(file);
      } catch (e) {
        toasts.push("error", uploadProblem(file, e));
      }
    }
    await load();
    busy = false;
  }

  async function remove(image: OverlayImage): Promise<void> {
    if (!(await confirmAsync({ title: t("studio.image_delete", { name: image.name }), danger: true, confirmLabel: t("common.delete") }))) return;
    try {
      await api(`/api/studio/images/${image.id}`, { method: "DELETE" });
    } catch (e) {
      toasts.error(e);
    }
    await load();
  }

  const kb = (n: number): string => (n >= 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);

  onMount(load);
</script>

<Modal title={t("studio.images")} {onclose} wide>
  <div
    class="drop"
    class:over
    role="group"
    aria-label={t("studio.images")}
    ondragover={(e) => { if (e.dataTransfer?.types.includes("Files")) { e.preventDefault(); over = true; } }}
    ondragleave={() => (over = false)}
    ondrop={(e) => { e.preventDefault(); over = false; void upload([...(e.dataTransfer?.files ?? [])]); }}
  >
    <div class="row">
      <button class="primary" disabled={busy} onclick={() => input?.click()}>{busy ? t("common.loading") : t("studio.image_upload")}</button>
      <span class="muted small">{t("studio.image_hint")}</span>
      <input
        bind:this={input}
        type="file"
        accept={IMAGE_TYPES.join(",")}
        multiple
        hidden
        onchange={(e) => { const files = [...(e.currentTarget.files ?? [])]; e.currentTarget.value = ""; void upload(files); }}
      />
    </div>
    {#if images?.length}
      <ul>
        {#each images as image (image.id)}
          <li>
            <button class="pick" title={image.name} onclick={() => onpick(image)}>
              <span class="pic"><img src={imageUrl(image.id)} alt="" loading="lazy" /></span>
              <span class="name">{image.name}</span>
            </button>
            <div class="row foot">
              <span class="muted small" title={image.used_by.join(", ")}>{kb(image.size)}{image.used_by.length ? ` · ${t("studio.image_used", { n: image.used_by.length })}` : ""}</span>
              <span class="spacer"></span>
              <button class="small" disabled={image.used_by.length > 0} title={image.used_by.length ? t("studio.image_in_use", { layouts: image.used_by.join(", ") }) : t("common.delete")} aria-label={t("studio.image_delete", { name: image.name })} onclick={() => remove(image)}>✕</button>
            </div>
          </li>
        {/each}
      </ul>
    {:else if images}
      <p class="muted">{t("studio.image_none")}</p>
    {/if}
  </div>
</Modal>

<style>
  .drop {
    display: grid;
    gap: 12px;
    min-height: 240px;
    align-content: start;
    border: 2px dashed transparent;
    border-radius: 8px;
  }
  .drop.over {
    border-color: var(--accent);
  }
  ul {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
    gap: 10px;
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    display: grid;
    gap: 4px;
    min-width: 0;
  }
  .pick {
    display: grid;
    gap: 4px;
    min-width: 0;
    padding: 6px;
    text-align: left;
  }
  .pic {
    display: grid;
    place-items: center;
    height: 96px;
    border-radius: 6px;
    background: repeating-conic-gradient(#3a4150 0 25%, #2a2f3a 0 50%) 0 0 / 16px 16px;
  }
  .pic img {
    max-width: 100%;
    max-height: 96px;
  }
  .name {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: 13px;
  }
  .foot {
    gap: 4px;
  }
  .small {
    font-size: 12px;
  }
  button.small {
    padding: 1px 7px;
  }
</style>
