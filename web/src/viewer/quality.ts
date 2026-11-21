// The canvas pixel ratio: the device's own, never below 1 and never above 2 (a 3x phone screen costs more than
// it shows). The performance monitor only moves between 1 and this value.

export const MAX_PIXEL_RATIO = 2;

/** The highest pixel ratio the canvas may use on a device that reports `deviceRatio`. */
export function maxPixelRatio(deviceRatio: number | undefined): number {
  if (!deviceRatio || !Number.isFinite(deviceRatio)) return 1;
  return Math.min(MAX_PIXEL_RATIO, Math.max(1, deviceRatio));
}
