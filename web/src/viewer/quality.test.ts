import { describe, expect, it } from "vitest";
import { FALLBACK_PIXEL_RATIO, FLIPFLOPS, fallbackPixelRatio, maxPixelRatio } from "./quality";

describe("max pixel ratio", () => {
  it("follows the device between 1 and 2", () => {
    expect(maxPixelRatio(1.5)).toBe(1.5);
    expect(maxPixelRatio(2)).toBe(2);
  });

  it("caps a 3x screen at 2", () => {
    expect(maxPixelRatio(3)).toBe(2);
  });

  it("never goes below 1, and treats a missing or odd ratio as 1", () => {
    expect(maxPixelRatio(0.75)).toBe(1);
    expect(maxPixelRatio(0)).toBe(1);
    expect(maxPixelRatio(undefined)).toBe(1);
    expect(maxPixelRatio(Number.NaN)).toBe(1);
  });
});

describe("the ratio the monitor settles on", () => {
  it("stops flipping after a few swings", () => {
    expect(Number.isFinite(FLIPFLOPS)).toBe(true);
    expect(FLIPFLOPS).toBe(3);
  });

  it("is 1.5, or the device ratio when that is lower", () => {
    expect(fallbackPixelRatio(3)).toBe(FALLBACK_PIXEL_RATIO);
    expect(fallbackPixelRatio(2)).toBe(1.5);
    expect(fallbackPixelRatio(1.25)).toBe(1.25);
    expect(fallbackPixelRatio(1)).toBe(1);
    expect(fallbackPixelRatio(undefined)).toBe(1);
  });
});
