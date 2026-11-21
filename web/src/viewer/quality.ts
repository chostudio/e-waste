// The canvas pixel ratio: the device's own, never below 1 and never above 2 (a 3x phone screen costs more than
// it shows). The performance monitor moves between 1 and this value, and after FLIPFLOPS swings it settles.

export const MAX_PIXEL_RATIO = 2;

/** The highest pixel ratio the canvas may use on a device that reports `deviceRatio`. */
export function maxPixelRatio(deviceRatio: number | undefined): number {
  if (!deviceRatio || !Number.isFinite(deviceRatio)) return 1;
  return Math.min(MAX_PIXEL_RATIO, Math.max(1, deviceRatio));
}

/** How many times the performance monitor may swing between its two ratios before it settles. */
export const FLIPFLOPS = 3;
export const FALLBACK_PIXEL_RATIO = 1.5;

/** The ratio to settle on once the monitor has swung FLIPFLOPS times: 1.5, never above the device's own. */
export function fallbackPixelRatio(deviceRatio: number | undefined): number {
  return Math.min(FALLBACK_PIXEL_RATIO, maxPixelRatio(deviceRatio));
}
