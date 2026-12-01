import { describe, expect, it } from "vitest";
import { boardRects, boxUv, grainLevels, labelBars, paintRects, paneRects, radialPixels, type Rect } from "./surface";

const overlap = (a: Rect, b: Rect) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const pixel = (pixels: Uint8Array, width: number, x: number, y: number) => [...pixels.slice((y * width + x) * 4, (y * width + x) * 4 + 4)];

describe("box mapping", () => {
  // One corner of a box, as three vertices that share a place and differ in the face they belong to.
  const place = [0.03, 0.01, -0.02];
  const positions = [...place, ...place, ...place];
  const normals = [0, 1, 0, 1, 0, 0, 0, 0, -1];

  it("gives two numbers for each vertex", () => {
    expect(boxUv(positions, normals, [0, 0, 0], [1, 1, 1])).toHaveLength(6);
  });

  it("flattens each vertex along the axis its face looks down", () => {
    const uv = boxUv(positions, normals, [0, 0, 0], [1, 1, 1]);
    expect([uv[0], uv[1]]).toEqual([Math.fround(0.03), Math.fround(-0.02)]); // top face: x and z
    expect([uv[2], uv[3]]).toEqual([Math.fround(-0.02), Math.fround(0.01)]); // side face: z and y
    expect([uv[4], uv[5]]).toEqual([Math.fround(0.03), Math.fround(0.01)]); // end face: x and y
  });

  it("measures from the origin in units of the size, each axis on its own", () => {
    const uv = boxUv([0.03, 0.01, -0.02], [0, 1, 0], [0.01, 0, -0.04], [0.04, 1, 0.08]);
    expect(uv[0]).toBeCloseTo(0.5, 6);
    expect(uv[1]).toBeCloseTo(0.25, 6);
  });

  it("maps the two far corners of a fitted face to 0 and 1", () => {
    const uv = boxUv([-1, 2, -3, 1, 2, 3], [0, -1, 0, 0, -1, 0], [-1, 0, -3], [2, 1, 6]);
    expect([...uv]).toEqual([0, 0, 1, 1]);
  });

  it("takes a slanted normal by its largest part, and a zero size as one", () => {
    const uv = boxUv([0.5, 0.25, 0.75], [0.3, -0.2, 0.9], [0, 0, 0], [0, 0, 0]);
    expect([...uv]).toEqual([0.5, 0.25]);
  });
});

describe("grain", () => {
  const meanStep = (levels: Uint8Array, size: number, dx: number, dy: number) => {
    let sum = 0;
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        sum += Math.abs(levels[y * size + x]! - levels[((y + dy) % size) * size + ((x + dx) % size)]!);
      }
    }
    return sum / (size * size);
  };

  it("is one level for each texel, and the same for the same seed", () => {
    const first = grainLevels(64, 16, 7);
    expect(first).toHaveLength(64 * 64);
    expect([...grainLevels(64, 16, 7)]).toEqual([...first]);
    expect([...grainLevels(64, 16, 8)]).not.toEqual([...first]);
  });

  it("uses the whole range from dark to light", () => {
    const levels = grainLevels(64, 16);
    expect(Math.min(...levels)).toBe(0);
    expect(Math.max(...levels)).toBe(255);
  });

  it("runs in streaks along a row when brushed: next to nothing changes along it, much across it", () => {
    const levels = grainLevels(128, 48);
    expect(meanStep(levels, 128, 0, 1)).toBeGreaterThan(meanStep(levels, 128, 1, 0) * 5);
  });

  it("has no direction when the streak is one texel", () => {
    const levels = grainLevels(128, 1);
    const ratio = meanStep(levels, 128, 0, 1) / meanStep(levels, 128, 1, 0);
    expect(ratio).toBeGreaterThan(0.8);
    expect(ratio).toBeLessThan(1.25);
  });

  it("repeats without a seam: the step over the edge is like any other step along the row", () => {
    const size = 128;
    const levels = grainLevels(size, 48);
    let seam = 0;
    let inner = 0;
    for (let y = 0; y < size; y++) {
      seam += Math.abs(levels[y * size + size - 1]! - levels[y * size]!);
      inner += Math.abs(levels[y * size + 40]! - levels[y * size + 41]!);
    }
    expect(seam).toBeLessThan(inner * 2 + size);
  });
});

describe("the label", () => {
  const bars = labelBars();

  it("is a set of bars, with a margin all round", () => {
    expect(bars.length).toBeGreaterThanOrEqual(8);
    for (const bar of bars) {
      expect(bar.x).toBeGreaterThanOrEqual(0.06);
      expect(bar.y).toBeGreaterThanOrEqual(0.06);
      expect(bar.x + bar.w).toBeLessThanOrEqual(0.94);
      expect(bar.y + bar.h).toBeLessThanOrEqual(0.94);
      expect(bar.w).toBeGreaterThan(0);
      expect(bar.h).toBeGreaterThan(0);
    }
  });

  it("has no bar over another", () => {
    for (const [index, bar] of bars.entries()) {
      for (const other of bars.slice(index + 1)) expect(overlap(bar, other), JSON.stringify([bar, other])).toBe(false);
    }
  });

  it("covers a part of the label, not most of it", () => {
    const covered = bars.reduce((sum, bar) => sum + bar.w * bar.h, 0);
    expect(covered).toBeGreaterThan(0.12);
    expect(covered).toBeLessThan(0.45);
  });

  it("is neutral grey: no colour that could pass for a brand's", () => {
    for (const bar of bars) {
      expect(bar.color[0]).toBe(bar.color[1]);
      expect(bar.color[1]).toBe(bar.color[2]);
    }
  });
});

describe("the board", () => {
  const rects = boardRects();

  it("is the same each time", () => {
    expect(boardRects()).toEqual(rects);
  });

  it("stays on the board", () => {
    for (const rect of rects) {
      expect(rect.x).toBeGreaterThanOrEqual(0);
      expect(rect.y).toBeGreaterThanOrEqual(0);
      expect(rect.x + rect.w).toBeLessThanOrEqual(1);
      expect(rect.y + rect.h).toBeLessThanOrEqual(1);
    }
  });

  it("has traces, pads and a few dark chips, and the chips do not sit on one another", () => {
    const dark = rects.filter((rect) => rect.color[0] + rect.color[1] + rect.color[2] < 120);
    const bright = rects.filter((rect) => rect.color[0] > 150 && rect.color[1] > 140);
    expect(dark.length).toBeGreaterThanOrEqual(3);
    expect(bright.length).toBeGreaterThanOrEqual(20);
    expect(rects.length).toBeGreaterThan(dark.length + bright.length);
    for (const [index, chip] of dark.entries()) {
      for (const other of dark.slice(index + 1)) expect(overlap(chip, other)).toBe(false);
    }
  });
});

describe("a light panel's panes", () => {
  it("is one pane over the whole panel when not divided", () => {
    expect(paneRects(1, 0.1)).toEqual([{ x: 0, y: 0, w: 1, h: 1, color: [255, 255, 255] }]);
  });

  it("divides the panel into a grid of equal white panes that reach its rim", () => {
    const panes = paneRects(3, 0.08);
    expect(panes).toHaveLength(9);
    const side = (1 - 2 * 0.08) / 3;
    for (const pane of panes) {
      expect(pane.w).toBeCloseTo(side, 9);
      expect(pane.h).toBeCloseTo(side, 9);
      expect(pane.color).toEqual([255, 255, 255]);
    }
    expect(Math.min(...panes.map((pane) => pane.x))).toBe(0);
    expect(Math.max(...panes.map((pane) => pane.x + pane.w))).toBeCloseTo(1, 9);
    expect(Math.max(...panes.map((pane) => pane.y + pane.h))).toBeCloseTo(1, 9);
  });

  it("leaves a dark bar of the asked width between neighbours", () => {
    const panes = paneRects(2, 0.1);
    for (const [index, pane] of panes.entries()) {
      for (const other of panes.slice(index + 1)) expect(overlap(pane, other)).toBe(false);
    }
    const columns = [...new Set(panes.map((pane) => pane.x))].sort((a, b) => a - b);
    expect(columns).toHaveLength(2);
    expect(columns[1]! - (columns[0]! + panes[0]!.w)).toBeCloseTo(0.1, 9);
  });
});

describe("painting rectangles", () => {
  const rects: Rect[] = [
    { x: 0.25, y: 0.25, w: 0.5, h: 0.5, color: [10, 20, 30] },
    { x: 0.5, y: 0.5, w: 0.25, h: 0.25, color: [200, 100, 50] },
  ];
  const pixels = paintRects(8, 4, [1, 2, 3], rects);

  it("fills four bytes for each pixel, all solid", () => {
    expect(pixels).toHaveLength(8 * 4 * 4);
    for (let index = 3; index < pixels.length; index += 4) expect(pixels[index]).toBe(255);
  });

  it("leaves the background where no rectangle lies", () => {
    expect(pixel(pixels, 8, 0, 0)).toEqual([1, 2, 3, 255]);
    expect(pixel(pixels, 8, 7, 3)).toEqual([1, 2, 3, 255]);
    expect(pixel(pixels, 8, 1, 1)).toEqual([1, 2, 3, 255]);
  });

  it("fills a rectangle from its near edge up to its far edge, and paints a later one over an earlier", () => {
    expect(pixel(pixels, 8, 2, 1)).toEqual([10, 20, 30, 255]);
    expect(pixel(pixels, 8, 3, 1)).toEqual([10, 20, 30, 255]);
    expect(pixel(pixels, 8, 4, 2)).toEqual([200, 100, 50, 255]);
    expect(pixel(pixels, 8, 5, 2)).toEqual([200, 100, 50, 255]);
    expect(pixel(pixels, 8, 6, 2)).toEqual([1, 2, 3, 255]);
    expect(pixel(pixels, 8, 2, 3)).toEqual([1, 2, 3, 255]);
  });

  it("draws a rectangle thinner than a pixel as one pixel, so a fine trace does not vanish", () => {
    const thin = paintRects(8, 8, [0, 0, 0], [{ x: 0.51, y: 0, w: 0.01, h: 1, color: [9, 9, 9] }]);
    expect(pixel(thin, 8, 4, 3)).toEqual([9, 9, 9, 255]);
    expect(pixel(thin, 8, 3, 3)).toEqual([0, 0, 0, 255]);
    expect(pixel(thin, 8, 5, 3)).toEqual([0, 0, 0, 255]);
  });
});

describe("a round pool", () => {
  const size = 32;
  const pixels = radialPixels(size, [200, 100, 50, 255], [20, 10, 0, 0]);

  it("is the inner colour in the middle and the outer colour at the rim and beyond", () => {
    expect(pixel(pixels, size, size / 2, size / 2)).toEqual([200, 100, 50, 255]);
    expect(pixel(pixels, size, 0, size / 2)).toEqual([20, 10, 0, 0]);
    expect(pixel(pixels, size, size / 2, size - 1)).toEqual([20, 10, 0, 0]);
    expect(pixel(pixels, size, 0, 0)).toEqual([20, 10, 0, 0]);
  });

  it("only falls off on the way out", () => {
    let last = 256;
    for (let x = size / 2; x < size; x++) {
      const red = pixel(pixels, size, x, size / 2)[0]!;
      expect(red).toBeLessThanOrEqual(last);
      last = red;
    }
  });

  it("holds the inner colour over the core, when one is asked for", () => {
    const cored = radialPixels(size, [255, 255, 255, 255], [0, 0, 0, 255], 0.5);
    expect(pixel(cored, size, size / 2 + 6, size / 2)).toEqual([255, 255, 255, 255]);
    expect(pixel(cored, size, size / 2 + 12, size / 2)[0]).toBeLessThan(255);
    expect(pixel(pixels, size, size / 2 + 6, size / 2)[0]).toBeLessThan(200);
  });
});
