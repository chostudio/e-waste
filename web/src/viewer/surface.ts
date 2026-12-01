// What the viewer draws on parts and behind them, as plain numbers: texture pixels and texture coordinates made
// in code. Nothing is downloaded, and nothing here needs a canvas or a graphics card, so all of it is tested.
// finish.ts and studio.ts wrap the pixels in three.js textures.
import type { Vec3 } from "../api/contracts";

/** Red, green and blue as bytes, in the sRGB a screen shows. */
export type Rgb8 = [number, number, number];
export type Rgba8 = [number, number, number, number];

/** A rectangle on the unit square, from its corner (x, y); y runs the way the texture's rows do. */
export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
  color: Rgb8;
}

/**
 * Texture coordinates for a mesh that has none (the model's parts carry positions and normals only): each
 * vertex is flattened along the axis its normal mostly points down, as if the texture were projected onto the
 * six sides of a box. A coordinate is the distance from `origin` in units of `size`, axis by axis: a size of one
 * tile repeats the texture, the part's own box as origin and size fits it once across a face.
 */
export function boxUv(positions: ArrayLike<number>, normals: ArrayLike<number>, origin: Vec3, size: Vec3): Float32Array {
  const count = Math.floor(positions.length / 3);
  const uv = new Float32Array(count * 2);
  const along = (index: number, axis: number) => (positions[index * 3 + axis]! - origin[axis]!) / (size[axis] || 1);
  for (let index = 0; index < count; index++) {
    const nx = Math.abs(normals[index * 3] ?? 0);
    const ny = Math.abs(normals[index * 3 + 1] ?? 0);
    const nz = Math.abs(normals[index * 3 + 2] ?? 0);
    // A face that looks along x is drawn on (z, y), along y on (x, z), along z on (x, y).
    const [u, v] = nx > ny && nx > nz ? [2, 1] : ny >= nz ? [0, 2] : [0, 1];
    uv[index * 2] = along(index, u!);
    uv[index * 2 + 1] = along(index, v!);
  }
  return uv;
}

/** A small seeded generator (mulberry32): the same seed gives the same texture on every device. */
function seeded(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * Grey levels 0..255 for a square texture of `size` texels a side, row by row: noise smeared along each row
 * over `streak` texels. A long streak is brushed metal, a streak of one is an even grain. The smear wraps
 * round the row's end, so the texture repeats without a seam, and the levels are stretched to the whole range.
 */
export function grainLevels(size: number, streak: number, seed = 1): Uint8Array {
  const random = seeded(seed);
  const noise = new Float32Array(size * size);
  for (let index = 0; index < noise.length; index++) noise[index] = random();
  const reach = Math.max(1, Math.min(size, Math.round(streak)));
  const smeared = new Float32Array(size * size);
  let low = Infinity;
  let high = -Infinity;
  for (let y = 0; y < size; y++) {
    const row = y * size;
    let sum = 0;
    for (let x = 0; x < reach; x++) sum += noise[row + x]!;
    for (let x = 0; x < size; x++) {
      smeared[row + x] = sum;
      low = Math.min(low, sum);
      high = Math.max(high, sum);
      sum += noise[row + ((x + reach) % size)]! - noise[row + x]!;
    }
  }
  const levels = new Uint8Array(size * size);
  const span = high - low || 1;
  for (let index = 0; index < levels.length; index++) levels[index] = Math.round(((smeared[index]! - low) / span) * 255);
  return levels;
}

const BAR: Rgb8 = [132, 132, 132];
const BAR_DARK: Rgb8 = [104, 104, 104];

/**
 * A drive's label with nothing to read on it: bars where the lines of print would be, a block where a code
 * would be. Neutral grey only, no name, no mark.
 */
export function labelBars(): Rect[] {
  const bar = (x: number, y: number, w: number, h: number, color: Rgb8 = BAR): Rect => ({ x, y, w, h, color });
  return [
    bar(0.1, 0.1, 0.52, 0.06, BAR_DARK),
    bar(0.1, 0.2, 0.4, 0.05),
    bar(0.7, 0.1, 0.2, 0.2, BAR_DARK),
    bar(0.1, 0.34, 0.22, 0.045),
    bar(0.1, 0.42, 0.22, 0.045),
    bar(0.1, 0.5, 0.22, 0.045),
    bar(0.4, 0.4, 0.2, 0.045),
    bar(0.4, 0.48, 0.2, 0.045),
    ...[0, 1, 2, 3].map((index) => bar(0.4 + index * 0.055, 0.58, 0.04, 0.05, BAR_DARK)),
    bar(0.1, 0.7, 0.24, 0.06),
    bar(0.1, 0.8, 0.18, 0.05),
    bar(0.64, 0.62, 0.26, 0.05),
    bar(0.64, 0.71, 0.2, 0.05),
    bar(0.58, 0.8, 0.32, 0.08, BAR_DARK),
  ];
}

const TRACE: Rgb8 = [62, 148, 98];
const CHIP: Rgb8 = [26, 27, 30];
const TIN: Rgb8 = [198, 194, 180];
const GOLD: Rgb8 = [206, 172, 92];
const PASSIVE: Rgb8 = [146, 118, 84];

/**
 * A circuit board with nothing to read on it: traces on a grid, a few black chips with their legs, a row of
 * gold contacts, test points and small passives. Later rectangles lie over earlier ones.
 */
export function boardRects(): Rect[] {
  const random = seeded(29);
  const rects: Rect[] = [];
  const cell = 1 / 32;
  const line = 0.006;
  // Traces: runs along the grid's lines, each with a turn at its end.
  for (let index = 0; index < 46; index++) {
    const x = (1 + Math.floor(random() * 30)) * cell;
    const y = (1 + Math.floor(random() * 30)) * cell;
    const run = (2 + Math.floor(random() * 9)) * cell;
    const turn = (1 + Math.floor(random() * 4)) * cell;
    if (random() < 0.5) {
      const w = Math.min(run, 1 - cell - x);
      rects.push({ x, y, w, h: line, color: TRACE });
      rects.push({ x: x + w - line, y, w: line, h: Math.min(turn, 1 - cell - y), color: TRACE });
    } else {
      const h = Math.min(run, 1 - cell - y);
      rects.push({ x, y, w: line, h, color: TRACE });
      rects.push({ x, y: y + h - line, w: Math.min(turn, 1 - cell - x), h: line, color: TRACE });
    }
  }
  // Test points and passives, scattered on the grid.
  for (let index = 0; index < 22; index++) {
    const x = (1 + Math.floor(random() * 30)) * cell;
    const y = (1 + Math.floor(random() * 30)) * cell;
    if (index % 2 === 0) rects.push({ x, y, w: 0.014, h: 0.014, color: TIN });
    else rects.push({ x, y, w: 0.026, h: 0.013, color: PASSIVE });
  }
  // Chips, each with a row of legs along its two long sides.
  const chips: [number, number, number, number][] = [
    [0.38, 0.34, 0.22, 0.3],
    [0.68, 0.2, 0.16, 0.16],
    [0.14, 0.52, 0.12, 0.16],
    [0.7, 0.6, 0.12, 0.14],
  ];
  for (const [x, y, w, h] of chips) {
    const legs = Math.max(4, Math.round(h / 0.022));
    const pitch = h / legs;
    for (let leg = 0; leg < legs; leg++) {
      const at = y + leg * pitch + pitch * 0.2;
      rects.push({ x: x - 0.014, y: at, w: 0.014, h: pitch * 0.6, color: TIN });
      rects.push({ x: x + w, y: at, w: 0.014, h: pitch * 0.6, color: TIN });
    }
    rects.push({ x, y, w, h, color: CHIP });
  }
  // The row of contacts at one edge, where the drive's cable plugs in.
  for (let index = 0; index < 14; index++) rects.push({ x: 0.05 + index * 0.02, y: 0.9, w: 0.012, h: 0.07, color: GOLD });
  return rects;
}

/**
 * A light panel divided as a window is: `panes` white squares a side, with a dark bar of width `bar` (a share
 * of the panel's width) between neighbours. The outer panes reach the panel's rim.
 */
export function paneRects(panes: number, bar: number): Rect[] {
  const count = Math.max(1, Math.round(panes));
  const side = (1 - (count - 1) * bar) / count;
  const rects: Rect[] = [];
  for (let row = 0; row < count; row++) {
    for (let column = 0; column < count; column++) {
      rects.push({ x: column * (side + bar), y: row * (side + bar), w: side, h: side, color: [255, 255, 255] });
    }
  }
  return rects;
}

/**
 * RGBA pixels, row by row, of `rects` painted in order over a background. A rectangle covers the pixels from
 * its near edge up to, not including, its far edge, and never fewer than one each way.
 */
export function paintRects(width: number, height: number, background: Rgb8, rects: readonly Rect[]): Uint8Array {
  const pixels = new Uint8Array(width * height * 4);
  const put = (index: number, color: Rgb8) => {
    pixels[index] = color[0];
    pixels[index + 1] = color[1];
    pixels[index + 2] = color[2];
    pixels[index + 3] = 255;
  };
  for (let index = 0; index < pixels.length; index += 4) put(index, background);
  for (const rect of rects) {
    const x0 = Math.max(0, Math.min(width - 1, Math.round(rect.x * width)));
    const y0 = Math.max(0, Math.min(height - 1, Math.round(rect.y * height)));
    const x1 = Math.min(width, Math.max(x0 + 1, Math.round((rect.x + rect.w) * width)));
    const y1 = Math.min(height, Math.max(y0 + 1, Math.round((rect.y + rect.h) * height)));
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) put((y * width + x) * 4, rect.color);
  }
  return pixels;
}

/**
 * RGBA pixels of a round pool on a square of `size` texels a side: `inner` in the middle, falling off smoothly
 * to `outer` at the square's edge and in its corners, so whatever carries the texture shows no edge. `core` is
 * the share of the radius that stays fully `inner` before the fall-off starts.
 */
export function radialPixels(size: number, inner: Rgba8, outer: Rgba8, core = 0): Uint8Array {
  const pixels = new Uint8Array(size * size * 4);
  const centre = size / 2;
  const radius = Math.max(1, size / 2 - 1);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const distance = Math.min(1, Math.hypot(x - centre, y - centre) / radius);
      const t = Math.max(0, (distance - core) / (1 - core));
      const fall = t * t * (3 - 2 * t);
      const index = (y * size + x) * 4;
      for (let channel = 0; channel < 4; channel++) {
        pixels[index + channel] = Math.round(inner[channel]! + (outer[channel]! - inner[channel]!) * fall);
      }
    }
  }
  return pixels;
}
