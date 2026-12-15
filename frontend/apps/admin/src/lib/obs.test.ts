import { describe, expect, it } from "vitest";
import { liveSlugs, needsSetup, type ObsState } from "./obs";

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
    expect(liveSlugs(state)).toEqual(["buehne"]);
    expect(liveSlugs({ ...state, program: "a" })).toEqual([]);
    expect(liveSlugs(null)).toEqual([]);
  });

  it("offers the setup only while OBS has nothing of ours", () => {
    expect(needsSetup(state)).toBe(false);
    expect(needsSetup({ ...state, scenes: [{ uuid: "x", name: "Szene", items: [] }] })).toBe(true);
    expect(needsSetup(null)).toBe(false);
  });
});
