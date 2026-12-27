// Small layout choices of the admin UI, kept per browser (localStorage).
// Losing them (private window, blocked storage) only resets the layout.

const KEY = "nltm.ui";

/** Scene studio, resizing: keep the aspect ratio by element type, always or never. */
export type RatioMode = "auto" | "keep" | "free";
const RATIO_MODES: readonly RatioMode[] = ["auto", "keep", "free"];

/** Side panels of the scene studio: width in px. */
export type PanelSide = "left" | "right";
export const PANEL_MIN = 200;
export const PANEL_MAX = 560;
const PANEL_DEFAULT: Record<PanelSide, number> = { left: 270, right: 320 };

function panelWidth(side: PanelSide, value: unknown): number {
  const n = typeof value === "number" && Number.isFinite(value) ? Math.round(value) : PANEL_DEFAULT[side];
  return Math.min(PANEL_MAX, Math.max(PANEL_MIN, n));
}

interface Stored {
  navCollapsed: boolean;
  studioPanels: Record<PanelSide, { open: boolean; width: number }>;
  tournamentHelp: boolean;
  tournamentFocus: boolean;
  studioFocus: boolean;
  alertSound: boolean;
  studioRatio: RatioMode;
  studioSnap: boolean;
}

export class UiPrefs {
  /** Turnier: the explanation above the bracket is open. */
  tournamentHelp = $state(false);
  /** Turnier: focus mode (bracket only, admin sidebar hidden). */
  tournamentFocus = $state(false);
  /** Scene studio: the editor gets the whole window (admin sidebar hidden). */
  studioFocus = $state(false);
  /** A short beep when a new problem appears (bell). */
  alertSound = $state(false);
  /** Scene studio: aspect ratio while resizing (Shift inverts it). */
  studioRatio = $state<RatioMode>("auto");
  /** Scene studio: snap to elements, stage and guide lines (Alt: never). */
  studioSnap = $state(true);

  /** Main menu folded to its icons. */
  navCollapsed = $state(false);
  #panels = $state({
    left: { open: true, width: PANEL_DEFAULT.left },
    right: { open: true, width: PANEL_DEFAULT.right },
  });

  constructor() {
    try {
      const raw = globalThis.localStorage?.getItem(KEY);
      if (!raw) return;
      const s = JSON.parse(raw) as Partial<Stored>;
      this.tournamentHelp = s.tournamentHelp === true;
      this.tournamentFocus = s.tournamentFocus === true;
      this.studioFocus = s.studioFocus === true;
      this.alertSound = s.alertSound === true;
      this.studioRatio = RATIO_MODES.includes(s.studioRatio as RatioMode) ? (s.studioRatio as RatioMode) : "auto";
      this.studioSnap = s.studioSnap !== false;
      this.navCollapsed = s.navCollapsed === true;
      for (const side of ["left", "right"] as const) {
        const p = s.studioPanels?.[side];
        this.#panels[side] = { open: p?.open !== false, width: panelWidth(side, p?.width) };
      }
    } catch {
      // nothing stored or unreadable: defaults
    }
  }

  save(): void {
    try {
      const data: Stored = {
        tournamentHelp: this.tournamentHelp,
        tournamentFocus: this.tournamentFocus,
        studioFocus: this.studioFocus,
        alertSound: this.alertSound,
        studioRatio: this.studioRatio,
        studioSnap: this.studioSnap,
        navCollapsed: this.navCollapsed,
        studioPanels: $state.snapshot(this.#panels),
      };
      globalThis.localStorage?.setItem(KEY, JSON.stringify(data));
    } catch {
      // storage blocked: the choice lasts for this visit only
    }
  }

  toggle(key: "tournamentHelp" | "tournamentFocus" | "studioFocus" | "alertSound" | "studioSnap" | "navCollapsed"): void {
    this[key] = !this[key];
    this.save();
  }

  panelOpen(side: PanelSide): boolean {
    return this.#panels[side].open;
  }

  panelWidth(side: PanelSide): number {
    return this.#panels[side].width;
  }

  /** null = the standard width; ``save`` false while dragging. */
  setPanelWidth(side: PanelSide, width: number | null, save = true): void {
    this.#panels[side].width = panelWidth(side, width);
    if (save) this.save();
  }

  togglePanel(side: PanelSide): void {
    this.#panels[side].open = !this.#panels[side].open;
    this.save();
  }

  /** Both away; when both are away, both back. */
  togglePanels(): void {
    const open = !this.#panels.left.open && !this.#panels.right.open;
    this.#panels.left.open = open;
    this.#panels.right.open = open;
    this.save();
  }

  setRatio(mode: RatioMode): void {
    this.studioRatio = mode;
    this.save();
  }
}

export const uiPrefs = new UiPrefs();
