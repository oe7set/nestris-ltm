import { afterEach, describe, expect, it, vi } from "vitest";
import { PANEL_MAX, UiPrefs } from "./uiPrefs.svelte";

function memoryStorage(initial: Record<string, string> = {}) {
  const data = new Map(Object.entries(initial));
  return {
    getItem: (k: string) => data.get(k) ?? null,
    setItem: (k: string, v: string) => void data.set(k, v),
    data,
  };
}

describe("UiPrefs", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("defaults without storage and survives a blocked one", () => {
    vi.stubGlobal("localStorage", {
      getItem: () => {
        throw new Error("blocked");
      },
      setItem: () => {
        throw new Error("blocked");
      },
    });
    const prefs = new UiPrefs();
    expect(prefs.tournamentHelp).toBe(false);
    expect(prefs.tournamentFocus).toBe(false);
    prefs.toggle("tournamentFocus"); // must not throw
    expect(prefs.tournamentFocus).toBe(true);
  });

  it("stores and reloads the choices", () => {
    const storage = memoryStorage();
    vi.stubGlobal("localStorage", storage);
    const prefs = new UiPrefs();
    prefs.toggle("tournamentHelp");
    expect(new UiPrefs().tournamentHelp).toBe(true);
    expect(new UiPrefs().tournamentFocus).toBe(false);
  });

  it("keeps panel widths in range and folds both panels", () => {
    vi.stubGlobal("localStorage", memoryStorage());
    const prefs = new UiPrefs();
    prefs.setPanelWidth("left", 5000);
    prefs.togglePanel("right");
    const again = new UiPrefs();
    expect([again.panelWidth("left"), again.panelWidth("right")]).toEqual([PANEL_MAX, null]);
    expect([again.panelOpen("left"), again.panelOpen("right")]).toEqual([true, false]);
    again.togglePanels(); // one is open: both away
    expect(again.panelOpen("left") || again.panelOpen("right")).toBe(false);
    again.togglePanels();
    expect(again.panelOpen("left") && again.panelOpen("right")).toBe(true);
    again.setPanelWidth("left", null);
    expect(again.panelWidth("left")).toBeNull();
    vi.stubGlobal("localStorage", memoryStorage({ "nltm.ui": '{"studioPanels":{"left":{"width":"x"}}}' }));
    expect(new UiPrefs().panelWidth("left")).toBeNull();
  });

  it("ignores garbage", () => {
    vi.stubGlobal("localStorage", memoryStorage({ "nltm.ui": "{not json" }));
    expect(new UiPrefs().tournamentHelp).toBe(false);
    vi.stubGlobal("localStorage", memoryStorage({ "nltm.ui": '{"tournamentHelp":"yes"}' }));
    expect(new UiPrefs().tournamentHelp).toBe(false);
  });
});
