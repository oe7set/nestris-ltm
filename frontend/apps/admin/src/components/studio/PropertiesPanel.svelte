<script lang="ts">
  // Right column of the studio: the selected element (position and size in
  // stage pixels, slot/pair, its own options, order), or tools for a
  // multiple selection (align, distribute).
  import { OPTIONAL_PAIR_TYPES, PAIR_TYPES, SLOT_TYPES, STAT_FIELDS } from "../../lib/editor/elements";
  import { clamp, type AlignMode, type Rect } from "../../lib/editor/geometry";
  import type { LayoutEditor } from "../../lib/editor/layoutEditor.svelte";
  import { t, tDynamic } from "../../lib/i18n.svelte";
  import { TEXT_SIZE_TYPES } from "../../lib/editor/textsize";
  import type { LayoutElement } from "../../lib/studio";
  import { imageUrl, layerName, measureImage, type OverlayImage } from "../../lib/images";
  import ImageLibrary from "./ImageLibrary.svelte";
  import TextSizeFields from "./TextSizeFields.svelte";

  /** ``nes``: the scene style (text sizes on the 8 px grid). */
  let { editor, nes = true }: { editor: LayoutEditor; nes?: boolean } = $props();
  /** W and H typed together keep the aspect ratio (chain button). */
  let linkWH = $state(false);
  const textSized = $derived(editor.sel.length > 0 && editor.sel.every((e) => TEXT_SIZE_TYPES.has(e.type)));

  let library = $state(false);

  /** Another picture in the same place: the width stays, the height follows. */
  async function swapImage(image: OverlayImage): Promise<void> {
    library = false;
    const el = editor.one;
    if (!el || el.type !== "image") return;
    const size = await measureImage(image.id);
    editor.patch(el.id, { props: { ...(el.props ?? {}), image: image.id }, name: layerName(image.name) || null, ...(size && !el.locked ? realRatio(el, size) : {}) });
  }

  function realRatio(el: LayoutElement, size: { w: number; h: number }): Rect {
    return clamp({ x: el.x, y: el.y, w: el.w, h: Math.max(8, Math.round((el.w * size.h) / size.w)) });
  }

  async function restoreRatio(el: LayoutElement): Promise<void> {
    const size = await measureImage(String(el.props?.image));
    if (size) editor.patch(el.id, realRatio(el, size));
  }

  const ALIGN_MODES: { mode: AlignMode; icon: string }[] = [
    { mode: "left", icon: "⇤" },
    { mode: "hcenter", icon: "↔" },
    { mode: "right", icon: "⇥" },
    { mode: "top", icon: "⤒" },
    { mode: "vcenter", icon: "↕" },
    { mode: "bottom", icon: "⤓" },
  ];
  /** ``standard`` only fills the colour field; unset follows the scene's colours. */
  const PULL_COLORS = [
    { prop: "color_lead", label: "studio.pull_lead", standard: "#00b800" },
    { prop: "color_behind", label: "studio.pull_behind", standard: "#f83800" },
    { prop: "color_neutral", label: "studio.pull_neutral", standard: "#7c7c7c" },
  ] as const;
  const GEOM = [
    { f: "x", label: "X" },
    { f: "y", label: "Y" },
    { f: "w", label: "builder_w" },
    { f: "h", label: "builder_h" },
  ] as const;
  const TEXT_ALIGN_TYPES = ["stat", "name", "hearts", "nametag", "title", "round", "text", "ranking"];
  /** Types with a box behind their content (prop "frame"). */
  const FRAME_TYPES = ["stat", "name", "nametag", "next", "title", "round", "diff_graph", "lead_bar", "ranking"];

  function frameOf(el: LayoutElement): string {
    const p = el.props ?? {};
    return typeof p.frame === "string" ? p.frame : p.boxed === false ? "none" : "nes";
  }

  /** One undo step; the older "boxed" goes away once "frame" says it. */
  function setFrame(el: LayoutElement, value: string): void {
    const props: Record<string, unknown> = { ...(el.props ?? {}) };
    delete props.boxed;
    if (value === "nes") delete props.frame;
    else props.frame = value;
    editor.patch(el.id, { props });
  }
</script>

<section class="panel block">
  <h2>{t("builder.properties")}</h2>
  {#if !editor.editable}
    <p class="muted small">{t("studio.builtin_props")}</p>
  {:else if editor.one}
    {@const el = editor.one}
    {@const p = el.props ?? {}}
    <div class="row title">
      <strong>{tDynamic(`builder.type_${el.type}`, el.type)}</strong>
      <span class="muted small">{el.id}</span>
    </div>

    <div class="geom" title={t("studio.pixels_hint")}>
      {#each GEOM as g (g.f)}
        <label>
          <span>{g.label === "X" || g.label === "Y" ? g.label : t(`studio.${g.label}`)}</span>
          <input type="number" step="1" value={el[g.f]} disabled={el.locked} onchange={(e) => editor.setGeom(el, g.f, e.currentTarget.value, linkWH)} />
          <span class="unit">px</span>
        </label>
      {/each}
      <button
        class="chain"
        class:on={linkWH}
        aria-pressed={linkWH}
        title={t("studio.link_wh")}
        aria-label={t("studio.link_wh")}
        onclick={() => (linkWH = !linkWH)}>{linkWH ? "🔗" : "⛓"}</button
      >
    </div>
    {#if el.type === "board"}
      <label class="field">{t("studio.board_fit")}
        <select value={p.fit ?? "contain"} onchange={(e) => editor.setProp(el, "fit", e.currentTarget.value === "stretch" ? "stretch" : null)}>
          <option value="contain">{t("studio.board_contain")}</option>
          <option value="stretch">{t("studio.board_stretch")}</option>
        </select>
      </label>
      <button class="small" disabled={el.locked} title={t("studio.fit_content_hint")} onclick={() => editor.fitToContent()}>{t("studio.fit_content")}</button>
    {/if}
    <div class="row wrap">
      <button class="small" disabled={el.locked} onclick={() => editor.centreSelected("x")}>{t("studio.centre_h")}</button>
      <button class="small" disabled={el.locked} onclick={() => editor.centreSelected("y")}>{t("studio.centre_v")}</button>
    </div>

    {#if SLOT_TYPES.has(el.type)}
      <label class="field">{t("builder.slot")}
        <select value={el.slot ?? 0} onchange={(e) => editor.patch(el.id, { slot: Number(e.currentTarget.value) })}>
          {#each editor.slotNumbers as s (s)}<option value={s}>{t("studio.slot_long", { n: s + 1 })}</option>{/each}
        </select>
      </label>
    {/if}
    {#if PAIR_TYPES.has(el.type) || OPTIONAL_PAIR_TYPES.has(el.type)}
      <label class="field">{t("builder.pair")}
        <select
          value={el.pair ?? ""}
          onchange={(e) => editor.patch(el.id, { pair: e.currentTarget.value === "" ? null : Number(e.currentTarget.value) })}
        >
          {#if OPTIONAL_PAIR_TYPES.has(el.type)}<option value="">{t("builder.pair_none")}</option>{/if}
          {#each editor.def.pairs as pair, i (i)}<option value={i}>P{i + 1}: {t("studio.slot_long", { n: pair[0] + 1 })} vs {pair[1] + 1}</option>{/each}
        </select>
      </label>
    {/if}

    {#if el.type === "stat"}
      <label class="field">{t("builder.field")}
        <select value={p.field ?? "score"} onchange={(e) => editor.setProp(el, "field", e.currentTarget.value)}>
          {#each STAT_FIELDS as f (f)}<option value={f}>{tDynamic(`builder.field_${f}`, f)}</option>{/each}
        </select>
      </label>
      <label class="field">{t("builder.label")}
        <input value={p.label ?? ""} placeholder={t("builder.label_auto")} maxlength="24" oninput={(e) => editor.setProp(el, "label", e.currentTarget.value)} />
      </label>
      <label class="check"><input type="checkbox" checked={p.show_label !== false} onchange={(e) => editor.setProp(el, "show_label", e.currentTarget.checked)} /> {t("builder.show_label")}</label>
    {/if}
    {#if el.type === "stat"}
      <label class="check"><input type="checkbox" checked={!!p.highlight} onchange={(e) => editor.setProp(el, "highlight", e.currentTarget.checked ? true : null)} /> {t("builder.highlight")}</label>
    {/if}
    {#if el.type === "name"}
      <label class="field">{t("builder.show")}
        <select value={p.show ?? "player"} onchange={(e) => editor.setProp(el, "show", e.currentTarget.value === "station" ? "station" : null)}>
          <option value="player">{t("builder.show_player")}</option>
          <option value="station">{t("builder.show_station")}</option>
        </select>
      </label>
    {/if}
    {#if el.type === "lead_bar"}
      <label class="check"><input type="checkbox" checked={p.show_value !== false} onchange={(e) => editor.setProp(el, "show_value", e.currentTarget.checked ? null : false)} /> {t("builder.show_value")}</label>
      <label class="check"><input type="checkbox" checked={!!p.flip} onchange={(e) => editor.setProp(el, "flip", e.currentTarget.checked ? true : null)} /> {t("builder.flip")}</label>
      <label class="field">{t("studio.pull_colors")}
        <select value={p.color_mode ?? ""} onchange={(e) => editor.setProp(el, "color_mode", e.currentTarget.value || null)}>
          <option value="">{t("studio.pull_fixed")}</option>
          <option value="good_bad">{t("studio.pull_good_bad")}</option>
          <option value="good_neutral">{t("studio.pull_good_neutral")}</option>
        </select>
      </label>
      {#if p.color_mode}
        <p class="muted small">{t("studio.pull_hint")}</p>
        {#each PULL_COLORS.filter((c) => c.prop !== "color_behind" || p.color_mode === "good_bad") as c (c.prop)}
          <div class="row color">
            <span>{t(c.label)}</span>
            <input type="color" aria-label={t(c.label)} value={typeof p[c.prop] === "string" ? p[c.prop] : c.standard} oninput={(e) => editor.setProp(el, c.prop, e.currentTarget.value)} />
            {#if p[c.prop]}<button class="link" onclick={() => editor.setProp(el, c.prop, null)}>{t("builder.color_auto")}</button>{/if}
          </div>
        {/each}
      {/if}
    {/if}
    {#if el.type === "frame" || el.type === "text"}
      <label class="field">{t("builder.tone")}
        <select value={p.tone ?? ""} onchange={(e) => editor.setProp(el, "tone", e.currentTarget.value || null)}>
          <option value="">{t("builder.color_auto")}</option>
          {#each ["a", "b", "accent"] as c (c)}<option value={c}>{tDynamic(`builder.tone_${c}`, c)}</option>{/each}
        </select>
      </label>
    {/if}
    {#if FRAME_TYPES.includes(el.type)}
      <label class="field">{el.type === "ranking" ? t("studio.frame_entries") : t("studio.frame")}
        <select value={frameOf(el)} onchange={(e) => setFrame(el, e.currentTarget.value)}>
          {#each ["nes", "panel", "none"] as f (f)}<option value={f}>{tDynamic(`studio.frame_${f}`, f)}</option>{/each}
        </select>
      </label>
    {/if}
    {#if el.type === "next"}
      <label class="check"><input type="checkbox" checked={p.show_label !== false} onchange={(e) => editor.setProp(el, "show_label", e.currentTarget.checked)} /> {t("builder.show_label")}</label>
    {/if}
    {#if el.type === "title" || el.type === "text"}
      <label class="field">{t("builder.text")}
        <input
          value={p.text ?? ""}
          placeholder={el.type === "title" ? t("builder.title_auto") : ""}
          maxlength={el.type === "title" ? 64 : 200}
          oninput={(e) => editor.setProp(el, "text", e.currentTarget.value)}
        />
      </label>
    {/if}
    {#if el.type === "text"}
      <label class="field">{t("builder.size")}
        <input type="number" min="8" max="160" value={p.size ?? 24} onchange={(e) => editor.setProp(el, "size", Math.min(160, Math.max(8, Number(e.currentTarget.value) || 24)))} />
      </label>
    {/if}
    {#if el.type === "image"}
      <button class="pic" title={t("studio.image_change")} onclick={() => (library = true)}><img src={imageUrl(String(p.image))} alt="" /></button>
      <div class="row wrap">
        <button class="small" onclick={() => (library = true)}>{t("studio.image_change")}</button>
        <button class="small" disabled={el.locked} title={t("studio.image_ratio_hint")} onclick={() => restoreRatio(el)}>{t("studio.image_ratio")}</button>
      </div>
      <label class="field">{t("studio.image_fit")}
        <select value={p.fit ?? "contain"} onchange={(e) => editor.setProp(el, "fit", e.currentTarget.value === "contain" ? null : e.currentTarget.value)}>
          {#each ["contain", "cover", "stretch"] as f (f)}<option value={f}>{tDynamic(`studio.image_fit_${f}`, f)}</option>{/each}
        </select>
      </label>
      <label class="field">{t("studio.image_opacity", { n: Number(p.opacity ?? 100) })}
        <input type="range" min="0" max="100" value={p.opacity ?? 100} oninput={(e) => editor.setProp(el, "opacity", e.currentTarget.value === "100" ? null : Number(e.currentTarget.value))} />
      </label>
      <label class="field">{t("studio.image_radius")}
        <input type="number" min="0" max="540" value={p.radius ?? 0} onchange={(e) => editor.setProp(el, "radius", Math.min(540, Math.max(0, Math.round(Number(e.currentTarget.value)) || 0)) || null)} />
      </label>
    {/if}
    {#if el.type === "ranking"}
      <label class="field">{t("builder.direction")}
        <select value={p.direction ?? "row"} onchange={(e) => editor.setProp(el, "direction", e.currentTarget.value)}>
          <option value="row">{t("builder.dir_row")}</option>
          <option value="column">{t("builder.dir_column")}</option>
        </select>
      </label>
      <label class="check"><input type="checkbox" checked={p.show_points !== false} onchange={(e) => editor.setProp(el, "show_points", e.currentTarget.checked ? null : false)} /> {t("studio.show_points")}</label>
    {/if}
    {#if textSized}
      <TextSizeFields {editor} elements={editor.sel} {nes} />
    {/if}
    {#if TEXT_ALIGN_TYPES.includes(el.type)}
      <label class="field">{t("builder.align_text")}
        <select
          value={p.align ?? (["nametag", "title", "round", "ranking"].includes(el.type) ? "center" : "left")}
          onchange={(e) => editor.setProp(el, "align", e.currentTarget.value)}
        >
          {#each ["left", "center", "right"] as a (a)}<option value={a}>{tDynamic(`builder.align_${a}`, a)}</option>{/each}
        </select>
      </label>
    {/if}
    {#if el.type === "stat" || el.type === "text"}
      <div class="row color">
        <span>{t("builder.color")}</span>
        <input type="color" value={typeof p.color === "string" ? p.color : "#fcfcfc"} oninput={(e) => editor.setProp(el, "color", e.currentTarget.value)} />
        {#if p.color}<button class="link" onclick={() => editor.setProp(el, "color", null)}>{t("builder.color_auto")}</button>{/if}
      </div>
    {/if}
    {#if el.type === "name"}
      <label class="check"><input type="checkbox" checked={!!p.show_rank} onchange={(e) => editor.setProp(el, "show_rank", e.currentTarget.checked)} /> {t("builder.show_rank")}</label>
    {/if}
    {#if el.type === "nametag"}
      <label class="check"><input type="checkbox" checked={!!p.show_round} onchange={(e) => editor.setProp(el, "show_round", e.currentTarget.checked)} /> {t("builder.show_round")}</label>
    {/if}
    {#if el.type === "camera"}
      <label class="check"><input type="checkbox" checked={p.framed !== false} onchange={(e) => editor.setProp(el, "framed", e.currentTarget.checked)} /> {t("builder.framed")}</label>
      <p class="muted small">{t("studio.camera_hint")}</p>
    {/if}
    {#if el.type === "frame"}
      <label class="field">{t("builder.frame_style")}
        <select value={p.style ?? "nes"} onchange={(e) => editor.setProp(el, "style", e.currentTarget.value)}>
          <option value="nes">{t("builder.frame_nes")}</option>
          <option value="panel">{t("builder.frame_panel")}</option>
        </select>
      </label>
    {/if}

    <div class="row wrap">
      <label class="check"><input type="checkbox" checked={!!el.hidden} onchange={(e) => editor.patch(el.id, { hidden: e.currentTarget.checked })} /> {t("builder.hidden")}</label>
      <label class="check"><input type="checkbox" checked={!!el.locked} onchange={(e) => editor.patch(el.id, { locked: e.currentTarget.checked })} /> {t("builder.locked")}</label>
    </div>

    <span class="label">{t("studio.order")}</span>
    <div class="row wrap">
      <button class="small" onclick={() => editor.restack(el.id, "top")}>{t("builder.to_front")}</button>
      <button class="small" onclick={() => editor.restack(el.id, "up")}>{t("builder.forward")}</button>
      <button class="small" onclick={() => editor.restack(el.id, "down")}>{t("builder.backward")}</button>
      <button class="small" onclick={() => editor.restack(el.id, "bottom")}>{t("builder.to_back")}</button>
    </div>
    <div class="row wrap">
      <button onclick={() => editor.duplicateSelected()}>{t("builder.duplicate")}</button>
      <button class="danger" disabled={el.locked} onclick={() => editor.removeSelected()}>{t("builder.delete")}</button>
    </div>
  {:else if editor.sel.length > 1}
    <p>{t("builder.selected_n", { n: editor.sel.length })}</p>
    {#if textSized}
      <TextSizeFields {editor} elements={editor.sel} {nes} />
    {/if}
    <span class="label">{t("builder.align")}</span>
    <div class="row wrap">
      {#each ALIGN_MODES as a (a.mode)}
        <button class="icon" title={tDynamic(`studio.align_${a.mode}`, a.mode)} aria-label={tDynamic(`studio.align_${a.mode}`, a.mode)} onclick={() => editor.alignSelected(a.mode)}>{a.icon}</button>
      {/each}
    </div>
    {#if editor.sel.length > 2}
      <div class="row wrap">
        <button class="small" onclick={() => editor.distributeSelected("x")}>{t("builder.distribute_h")}</button>
        <button class="small" onclick={() => editor.distributeSelected("y")}>{t("builder.distribute_v")}</button>
      </div>
    {/if}
    <div class="row wrap">
      <button class="small" onclick={() => editor.centreSelected("x")}>{t("studio.centre_h")}</button>
      <button class="small" onclick={() => editor.centreSelected("y")}>{t("studio.centre_v")}</button>
    </div>
    <div class="row wrap">
      <button onclick={() => editor.duplicateSelected()}>{t("builder.duplicate")}</button>
      <button class="danger" onclick={() => editor.removeSelected()}>{t("builder.delete")}</button>
    </div>
  {:else}
    <p class="muted small">{t("builder.nothing_selected")}</p>
    <p class="muted small">{t("studio.keys_hint")}</p>
  {/if}
</section>

{#if library}
  <ImageLibrary onpick={swapImage} onclose={() => (library = false)} />
{/if}

<style>
  .pic {
    display: grid;
    place-items: center;
    height: 110px;
    padding: 4px;
    background: repeating-conic-gradient(#3a4150 0 25%, #2a2f3a 0 50%) 0 0 / 16px 16px;
  }
  .pic img {
    max-width: 100%;
    max-height: 100px;
  }
  .block {
    display: grid;
    gap: 10px;
    align-content: start;
  }
  h2 {
    margin: 0;
    font-size: 15px;
  }
  .title {
    gap: 8px;
    align-items: baseline;
  }
  .label {
    font-size: 13px;
    color: var(--muted);
  }
  .geom {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
  }
  .geom label {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 6px;
    font-size: 13px;
  }
  .chain {
    grid-column: 1 / -1;
    justify-self: end;
    padding: 0 8px;
    font-size: 12px;
  }
  .geom input {
    min-width: 0;
    width: 100%;
  }
  .unit {
    color: var(--muted);
    font-size: 12px;
  }
  .wrap {
    flex-wrap: wrap;
    gap: 6px;
  }
  .small {
    padding: 3px 10px;
    font-size: 13px;
  }
  .icon {
    min-width: 34px;
    padding: 4px 8px;
  }
  .color {
    gap: 8px;
    align-items: center;
  }
  .color input {
    width: 34px;
    height: 26px;
    padding: 0;
  }
</style>
