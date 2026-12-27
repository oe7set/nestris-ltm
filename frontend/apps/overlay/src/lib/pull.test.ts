import { describe, expect, it } from "vitest";
import { NEUTRAL, pullColors } from "./pull";

const G = "var(--good)";
const B = "var(--bad)";

describe("pullColors", () => {
  it("keeps the players' own colours without a mode", () => {
    expect(pullColors(undefined, 100, false)).toBeNull();
    expect(pullColors("whatever", 100, false)).toBeNull();
  });

  it("follows the leader, left and right, and swapped sides", () => {
    expect(pullColors("good_bad", 100, false)).toEqual({ left: G, right: B });
    expect(pullColors("good_bad", -100, false)).toEqual({ left: B, right: G });
    expect(pullColors("good_bad", 100, true)).toEqual({ left: B, right: G });
    expect(pullColors("good_bad", -100, true)).toEqual({ left: G, right: B });
    expect(pullColors("good_neutral", 100, false)).toEqual({ left: G, right: NEUTRAL });
  });

  it("is neutral on both sides in a tie", () => {
    for (const mode of ["good_bad", "good_neutral"]) {
      expect(pullColors(mode, 0, false)).toEqual({ left: NEUTRAL, right: NEUTRAL });
      expect(pullColors(mode, 0, true, { neutral: "#112233" })).toEqual({ left: "#112233", right: "#112233" });
    }
  });

  it("takes own colours, but only well-formed ones", () => {
    expect(pullColors("good_bad", 1, false, { lead: "#00ff00", behind: "#ff0000" })).toEqual({ left: "#00ff00", right: "#ff0000" });
    expect(pullColors("good_bad", 1, false, { lead: "red;x", behind: null })).toEqual({ left: G, right: B });
  });
});
