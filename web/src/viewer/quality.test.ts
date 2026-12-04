import { describe, expect, it } from "vitest";
import {
  FALLBACK_PIXEL_RATIO,
  FLIPFLOPS,
  fallbackPixelRatio,
  initialQuality,
  maxPixelRatio,
  nextQuality,
  occlusionOn,
  type Report,
} from "./quality";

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

describe("the ratio as the monitor reports", () => {
  const run = (reports: Report[], deviceRatio: number) =>
    reports.reduce((quality, report) => nextQuality(quality, report, deviceRatio), initialQuality(deviceRatio));

  it("keeps a fast phone at its full ratio however often it reports a good frame rate", () => {
    const quality = run(["up", "up", "up", "up", "up", "up"], 3);
    expect(quality).toMatchObject({ ratio: 2, swings: 0, settled: false });
  });

  it("drops a slow phone to 1 and keeps it there", () => {
    expect(run(["down"], 2).ratio).toBe(1);
    expect(run(["down", "down", "down", "down"], 2)).toMatchObject({ ratio: 1, swings: 0, settled: false });
  });

  it("follows a single change of mind", () => {
    expect(run(["down", "up"], 2)).toMatchObject({ ratio: 2, swings: 1, settled: false });
    expect(run(["up", "up", "down"], 2)).toMatchObject({ ratio: 1, swings: 1, settled: false });
  });

  it("settles in the middle after three changes of direction, and then stays", () => {
    const swinging = run(["down", "up", "down", "up"], 2);
    expect(swinging).toMatchObject({ ratio: 1.5, swings: FLIPFLOPS, settled: true });
    expect(nextQuality(swinging, "down", 2)).toBe(swinging);
    expect(nextQuality(swinging, "up", 2)).toBe(swinging);
    // Never above the device's own ratio.
    expect(run(["down", "up", "down", "up"], 1.25).ratio).toBe(1.25);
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

describe("occlusion", () => {
  it("is on before any report and after an up", () => {
    expect(occlusionOn(initialQuality(2))).toBe(true);
    expect(occlusionOn(nextQuality(initialQuality(2), "up", 2))).toBe(true);
  });

  it("goes off with a down and back on with an up", () => {
    const down = nextQuality(initialQuality(2), "down", 2);
    expect(occlusionOn(down)).toBe(false);
    expect(occlusionOn(nextQuality(down, "up", 2))).toBe(true);
  });
});
