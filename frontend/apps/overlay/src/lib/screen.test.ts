import { describe, expect, it } from "vitest";
import { clock, screenId } from "./screen.svelte";

describe("screens", () => {
  it("reads the screen from the address", () => {
    expect(screenId("/screen/break")).toBe("break");
    expect(screenId("/o/buehne")).toBeNull();
  });
  it("formats the countdown", () => {
    expect(clock(545_000)).toBe("9:05");
    expect(clock(3_600_000)).toBe("1:00:00");
    expect(clock(200)).toBe("0:01"); // not over yet
    expect(clock(0)).toBe("0:00");
    expect(clock(-5000)).toBe("0:00");
  });
});
