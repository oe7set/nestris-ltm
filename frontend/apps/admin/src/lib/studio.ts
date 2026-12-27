// Scene studio: shared types and helpers (gallery, scene editor, builder).

import { ApiError, buildUrl, errorDetail } from "./api";

export type Style = "nes" | "modern";
export type Flow = "phase" | "quali" | "rounds";
export const FLOWS: Flow[] = ["phase", "quali", "rounds"];
export const THEME_KEYS = ["accent", "frame", "inner", "panel", "text", "good", "bad"] as const;
export type ThemeKey = (typeof THEME_KEYS)[number];
export const SHOW_KEYS = ["header", "diff_graph", "versus", "pace", "burn", "hearts", "next"] as const;
export type ShowKey = (typeof SHOW_KEYS)[number];
export const MODES = ["none", "top2_advance", "worst_out", "winner_only"] as const;

/** Defaults of the NES theme (nes.css), shown in the colour pickers. */
export const THEME_DEFAULTS: Record<ThemeKey, string> = {
  accent: "#f8b800",
  frame: "#fcfcfc",
  inner: "#3cbcfc",
  panel: "#000000",
  text: "#fcfcfc",
  good: "#58d854",
  bad: "#f83800",
};

export interface SceneSettings {
  style: Style;
  lang: "de" | "en";
  background: "transparent" | "dark";
  camera_frames: boolean;
  title?: string | null;
  theme: Partial<Record<ThemeKey, string>>;
  show: Record<ShowKey, boolean>;
  replay?: unknown;
}

export interface SlotRow {
  slot: number;
  station_id: string | null;
  label_override: string | null;
  name_override: string | null;
}

export interface SceneRow {
  id: number;
  slug: string;
  /** Former addresses; they still open the scene. */
  aliases: string[];
  /** Its id in the OBS catalogue; never changes. */
  obs_key: string;
  name: string;
  layout: string;
  mode: string;
  /** phase = follows the tournament (quali before FIX, rounds after) | quali | rounds */
  flow: Flow;
  settings: SceneSettings;
  slots: SlotRow[];
  round: number | null;
  rounds?: number[];
  clients: number;
  updated_at: string;
  /** Player view: follows this slot of that main scene. */
  source_scene_id: number | null;
  source_slot: number | null;
}

/** An entry of GET /api/scenes/layouts (built-in or own). */
export interface LayoutInfo {
  id: string;
  slots: number;
  title_de: string;
  title_en: string;
  description_de: string;
  description_en: string;
  pairs: [number, number][];
  supports_modes: boolean;
  custom: boolean;
}

export interface CustomLayout {
  id: string;
  key: string;
  name: string;
  description: string;
  version: number;
  slots: number | null;
  pairs: [number, number][];
  valid: boolean;
  updated_at: string | null;
  /** The template it was made from ("reset" goes back to it). */
  template_id?: string | null;
  used_by?: string[];
  definition?: LayoutDefinition;
}

/** A template of GET /api/studio/templates (core/layout_templates.py). */
export interface Template {
  id: string;
  name_de: string;
  name_en: string;
  description_de: string;
  description_en: string;
  /** The fixed layout it reproduces. */
  builtin: string | null;
  players: number;
  featured: boolean;
  /** "player": one player with the opponent, made for player views. */
  perspective?: "player" | null;
  side?: "left" | "right" | null;
  definition: LayoutDefinition;
}

/** What a scene's layout becomes: a template (own copy), an own or a fixed layout. */
export type LayoutChoice =
  | { kind: "template"; template: Template }
  | { kind: "layout"; key: string };

export type ElementType =
  | "board" | "next" | "stat" | "name" | "hearts" | "nametag" | "camera"
  | "versus" | "diff_graph" | "lead_bar" | "title" | "round" | "text" | "frame" | "ranking" | "image";

export interface LayoutElement {
  id: string;
  type: ElementType;
  slot?: number | null;
  pair?: number | null;
  x: number;
  y: number;
  w: number;
  h: number;
  z?: number;
  hidden?: boolean;
  locked?: boolean;
  /** Name of the layer (editor only). */
  name?: string | null;
  props?: Record<string, unknown>;
}

/**
 * A linked slot (or pair, ``pair: true``): its elements are copies of slot
 * ``from``'s, mirrored at the stage's centre lines, then moved by dx/dy
 * (editor only: lib/editor/links.ts; core/overlay_layout.py checks it).
 */
export interface SlotLink {
  from: number;
  to: number;
  pair?: boolean;
  flip_x?: boolean;
  flip_y?: boolean;
  dx?: number;
  dy?: number;
}

export interface LayoutDefinition {
  schema: 1;
  canvas?: { w: number; h: number };
  slots: number;
  pairs: [number, number][];
  elements: LayoutElement[];
  links?: SlotLink[];
}

/** What the overlay preview iframe needs (overlay lib/host.svelte.ts). */
export interface PreviewConfig {
  scene: {
    slug: string;
    name: string;
    layout: string;
    mode: string;
    auto_round: boolean;
    qualifying?: boolean;
    settings: Partial<SceneSettings>;
    pairs: [number, number][];
  };
  slots: number;
  names?: (string | null)[];
  definition?: LayoutDefinition | null;
  liveSlug?: string | null;
}

export function defaultSettings(): SceneSettings {
  return {
    style: "nes",
    lang: "de",
    background: "transparent",
    camera_frames: false,
    title: null,
    theme: {},
    show: { header: true, diff_graph: true, versus: true, pace: true, burn: true, hearts: true, next: true },
  };
}

/** Settings as the server stores them (no empty title, no replay). */
export function cleanSettings(s: SceneSettings): Omit<SceneSettings, "replay"> {
  const { replay: _replay, ...rest } = s;
  const title = (rest.title ?? "").trim();
  const theme: Partial<Record<ThemeKey, string>> = {};
  for (const k of THEME_KEYS) {
    const v = rest.theme[k];
    if (v && /^#[0-9a-fA-F]{6}$/.test(v)) theme[k] = v;
  }
  return { ...rest, title: title || null, theme };
}

export function previewOf(
  scene: { slug: string; name: string; layout: string; mode?: string; qualifying?: boolean; settings: SceneSettings },
  layout: { slots: number; pairs: [number, number][] } | undefined,
  extra: Partial<PreviewConfig> = {},
): PreviewConfig {
  return {
    scene: {
      slug: scene.slug || "preview",
      name: scene.name || "Preview",
      layout: scene.layout,
      mode: scene.mode ?? "none",
      auto_round: false,
      qualifying: scene.qualifying ?? false,
      settings: cleanSettings(scene.settings),
      pairs: layout?.pairs ?? [],
    },
    slots: layout?.slots ?? 2,
    ...extra,
  };
}

/** Preview of a bare definition (template, own layout) with default settings. */
export function definitionPreview(definition: LayoutDefinition, name: string, style: Style = "nes"): PreviewConfig {
  return {
    scene: {
      slug: "preview",
      name,
      layout: "custom:preview",
      mode: definition.pairs.length || definition.slots < 3 ? "none" : "top2_advance",
      auto_round: false,
      settings: { ...defaultSettings(), style },
      pairs: definition.pairs,
    },
    slots: definition.slots,
    definition,
  };
}

/** What a new scene shows (first step of the dialog, groups of the templates). */
export type TemplateKind = "4" | "2" | "view" | "1";
export const TEMPLATE_KINDS: TemplateKind[] = ["4", "2", "view", "1"];

export function kindOf(tpl: Pick<Template, "players" | "perspective">): TemplateKind {
  if (tpl.perspective === "player") return "view";
  return tpl.players >= 4 ? "4" : tpl.players === 2 ? "2" : "1";
}

/** Name of a player-view template without its side ("Duell (links)" -> "Duell"). */
export const withoutSide = (name: string): string => name.replace(/ \([^)]*\)$/, "");

/** The slot playing against ``slot``, null without a pair. */
export function partnerOf(pairs: [number, number][] | undefined, slot: number): number | null {
  for (const [a, b] of pairs ?? []) {
    if (a === slot) return b;
    if (b === slot) return a;
  }
  return null;
}

/** The side a slot has in its pair: the first player is on the left. */
export const sideOf = (pairs: [number, number][] | undefined, slot: number): "left" | "right" =>
  (pairs ?? []).some((p) => p[1] === slot) ? "right" : "left";

export interface SceneGroup {
  main: SceneRow;
  /** Player views that follow it, by player. */
  views: SceneRow[];
}

/** Scenes with their player views; a view without its main scene stands alone. */
export function groupScenes(scenes: SceneRow[]): SceneGroup[] {
  const ids = new Set(scenes.map((s) => s.id));
  return scenes
    .filter((s) => s.source_scene_id === null || !ids.has(s.source_scene_id))
    .map((main) => ({
      main,
      views: scenes
        .filter((s) => s.source_scene_id === main.id)
        .sort((a, b) => (a.source_slot ?? 0) - (b.source_slot ?? 0) || a.id - b.id),
    }));
}

/** Slug from a name: lowercase, digits, dashes. */
export const isSlug = (slug: string): boolean => /^[a-z0-9][a-z0-9-]{0,63}$/.test(slug);

export function slugify(name: string): string {
  return (
    name
      .toLowerCase()
      .replace(/ä/g, "ae")
      .replace(/ö/g, "oe")
      .replace(/ü/g, "ue")
      .replace(/ß/g, "ss")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 64) || "szene"
  );
}

/** Download an export from the server as a file (cookie session). */
export async function downloadExport(query: Record<string, string>): Promise<void> {
  const response = await fetch(buildUrl("/api/studio/export", query), { credentials: "same-origin" });
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    throw new ApiError(response.status, errorDetail(body, `export failed (${response.status})`));
  }
  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") ?? "";
  const name = /filename="([^"]+)"/.exec(disposition)?.[1] ?? "nestrisltm.nltm-scenes.json";
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  // Generous: the desktop app asks where to save before it reads the blob.
  setTimeout(() => URL.revokeObjectURL(url), 120_000);
}

export const MAX_IMPORT_BYTES = 40 * 1024 * 1024;

/** Read an import file (size checked before reading, JSON parsed). */
export async function readImportFile(file: File): Promise<unknown> {
  if (file.size > MAX_IMPORT_BYTES) throw new Error("file larger than 40 MB");
  const text = await file.text();
  try {
    return JSON.parse(text) as unknown;
  } catch {
    throw new Error("not a JSON file");
  }
}
