// The canvas pixel ratio: the device's own, never below 1 and never above 2 (a 3x phone screen costs more than
// it shows). The performance monitor moves it between 1 and that value; a device that keeps swinging between
// the two settles on a ratio in the middle.

export const MAX_PIXEL_RATIO = 2;

/** The highest pixel ratio the canvas may use on a device that reports `deviceRatio`. */
export function maxPixelRatio(deviceRatio: number | undefined): number {
  if (!deviceRatio || !Number.isFinite(deviceRatio)) return 1;
  return Math.min(MAX_PIXEL_RATIO, Math.max(1, deviceRatio));
}

/** How many times the ratio may change direction before it settles. */
export const FLIPFLOPS = 3;
export const FALLBACK_PIXEL_RATIO = 1.5;

/** The ratio to settle on once the monitor has swung FLIPFLOPS times: 1.5, never above the device's own. */
export function fallbackPixelRatio(deviceRatio: number | undefined): number {
  return Math.min(FALLBACK_PIXEL_RATIO, maxPixelRatio(deviceRatio));
}

/** What the performance monitor reports: the frame rate is comfortably high ("up") or too low ("down"). */
export type Report = "up" | "down";

export interface Quality {
  ratio: number;
  /** The last report that changed the ratio's direction. */
  last: Report | null;
  /** How many times the direction has changed. */
  swings: number;
  settled: boolean;
}

export function initialQuality(deviceRatio: number | undefined): Quality {
  return { ratio: maxPixelRatio(deviceRatio), last: null, swings: 0, settled: false };
}

/**
 * The quality after one report. Only a change of direction counts as a swing: a fast phone that reports "up"
 * again and again stays at its full ratio, and a slow one that reports "down" stays at 1. The monitor's own
 * counter counts every report, which settled a fast phone at 1.5 after three good ones. After FLIPFLOPS swings
 * the ratio settles and later reports change nothing.
 */
export function nextQuality(quality: Quality, report: Report, deviceRatio: number | undefined): Quality {
  if (quality.settled) return quality;
  const swings = quality.last !== null && quality.last !== report ? quality.swings + 1 : quality.swings;
  if (swings >= FLIPFLOPS) {
    return { ratio: fallbackPixelRatio(deviceRatio), last: report, swings, settled: true };
  }
  return { ratio: report === "up" ? maxPixelRatio(deviceRatio) : 1, last: report, swings, settled: false };
}

/**
 * Whether the viewer draws ambient occlusion (the darkening in corners and under parts). It costs one more depth
 * and normal pass a frame, so it goes off with the first "down" report and comes back with an "up". Once the
 * ratio has settled, the report that settled it decides.
 */
export function occlusionOn(quality: Quality): boolean {
  return quality.last !== "down";
}
