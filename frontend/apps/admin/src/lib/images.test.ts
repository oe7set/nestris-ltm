import { describe, expect, it } from "vitest";
import { layerName, startSize } from "./images";

describe("images", () => {
  it("starts in real proportions, at most 60 % of the stage", () => {
    expect(startSize({ w: 300, h: 200 })).toEqual({ w: 300, h: 200 });
    expect(startSize({ w: 3840, h: 2160 })).toEqual({ w: 1152, h: 648 });
    const tall = startSize({ w: 1000, h: 4000 });
    expect(tall).toEqual({ w: 162, h: 648 });
    expect(startSize({ w: 4000, h: 2 })).toEqual({ w: 1152, h: 8 });
    expect(startSize(null)).toEqual({ w: 480, h: 270 });
  });

  it("names the layer after the file", () => {
    expect(layerName("Sponsor Logo.png")).toBe("Sponsor Logo");
    expect(layerName("v1.2 neu.webp")).toBe("v1.2 neu");
    expect(layerName("x".repeat(80) + ".png")).toHaveLength(48);
  });
});
