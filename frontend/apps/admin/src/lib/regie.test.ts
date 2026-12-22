import { describe, expect, it } from "vitest";
import { stationRows, type RegieStation } from "./regie";
import { groupScenes, partnerOf, sideOf, withoutSide, type SceneRow } from "./studio";

const st = (id: string, partner: string | null): RegieStation => ({ id, partner_station_id: partner }) as RegieStation;
const ids = (rows: RegieStation[][]): string[][] => rows.map((r) => r.map((s) => s.id));

describe("stationRows", () => {
  it("puts opponents side by side in station order", () => {
    expect(ids(stationRows([st("1", "2"), st("2", "1"), st("3", "4"), st("4", "3")]))).toEqual([["1", "2"], ["3", "4"]]);
    expect(ids(stationRows([st("1", "3"), st("2", "4"), st("3", "1"), st("4", "2")]))).toEqual([["1", "3"], ["2", "4"]]);
  });
  it("keeps every station exactly once", () => {
    // 1 waits for 2, but 2 plays against 3.
    expect(ids(stationRows([st("1", "2"), st("2", "3"), st("3", "2")]))).toEqual([["1"], ["2", "3"]]);
    expect(ids(stationRows([st("1", null), st("2", "9")]))).toEqual([["1"], ["2"]]);
  });
});

describe("player views", () => {
  const scene = (id: number, source: number | null = null, slot: number | null = null): SceneRow =>
    ({ id, source_scene_id: source, source_slot: slot }) as SceneRow;

  it("groups views under their main scene, by player", () => {
    const groups = groupScenes([scene(1), scene(5, 1, 2), scene(4, 1, 0), scene(6, 99, 0), scene(2)]);
    expect(groups.map((g) => [g.main.id, g.views.map((v) => v.id)])).toEqual([[1, [4, 5]], [6, []], [2, []]]);
  });
  it("knows opponent and side", () => {
    const pairs: [number, number][] = [[0, 1], [2, 3]];
    expect([0, 1, 2, 3].map((s) => partnerOf(pairs, s))).toEqual([1, 0, 3, 2]);
    expect([0, 1, 2, 3].map((s) => sideOf(pairs, s))).toEqual(["left", "right", "left", "right"]);
    expect(partnerOf([], 0)).toBeNull();
    expect(withoutSide("Duell (links)")).toBe("Duell");
  });
});
