import { describe, expect, it } from "vitest";
import { liveSlug, needsSetup, type ObsState } from "./obs";

const state: ObsState = {
  program: "b",
  preview: "",
  studio_mode: false,
  scenes: [
    { uuid: "a", name: "Pause", items: [{ id: "screen:break" }] },
    { uuid: "b", name: "Bühne", items: [{ id: "view:bracket" }, { id: "scene:buehne" }] },
  ],
};

describe("OBS dock", () => {
  it("finds the NestrisLTM scenes on air", () => {
    const scenes = [{ slug: "andere", obs_key: "andere" }, { slug: "neu", obs_key: "buehne" }];
    expect(liveSlug(state, scenes)).toBe("neu"); // by the key, the address was changed
    expect(liveSlug(state, [])).toBe(null);
    expect(liveSlug({ ...state, program: "a" }, scenes)).toBe(null);
    expect(liveSlug(null, scenes)).toBe(null);
  });

  it("offers the setup only while OBS has nothing of ours", () => {
    expect(needsSetup(state)).toBe(false);
    expect(needsSetup({ ...state, scenes: [{ uuid: "x", name: "Szene", items: [] }] })).toBe(true);
    expect(needsSetup(null)).toBe(false);
  });
});
