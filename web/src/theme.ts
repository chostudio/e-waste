// The page's colours that the 3D view paints itself, where CSS cannot reach. Each equals a token at the top of
// style.css; theme.test.ts reads the stylesheet and fails when they drift apart.

/** --bg, the blue paper. The manual's backdrop has this colour in its middle (viewer/Viewer.tsx). */
export const BACKGROUND = "#f0f0ef";

/** --accent, the yellow mark. The outline and the faint tint of the part a step is about. */
export const ACCENT = "#b83b00";

/** A "#rrggbb" colour as its three 0..255 channels. */
export function channels(hex: string): [number, number, number] {
  const value = Number.parseInt(hex.replace("#", ""), 16);
  return [(value >> 16) & 255, (value >> 8) & 255, value & 255];
}
