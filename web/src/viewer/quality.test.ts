import { describe, expect, it } from "vitest";
import { maxPixelRatio } from "./quality";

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
