import { describe, expect, it } from "vitest";
import {
  type AtlasFrame,
  atTime,
  bridgeShare,
  bridges,
  clock,
  declutter,
  nearestReal,
  previewUrl,
  realPath,
  type Source,
  sourcePath,
  tileBackground,
  tileOf,
} from "./model";

function frame(s: Source, t: number, st: string, nb: number[] = []): AtlasFrame {
  return { s, i: Math.round(t), t, st, p: [0, 0, 0], nb, sim: nb.map(() => 0.9), vote: st, votes: 10 };
}

describe("clock", () => {
  it("writes minutes and two-digit seconds", () => {
    expect(clock(0)).toBe("0:00");
    expect(clock(75.4)).toBe("1:15");
    expect(clock(664)).toBe("11:04");
  });
});

describe("paths", () => {
  const frames = [frame("r", 3, "lid"), frame("f", 1, "sealed"), frame("r", 1, "other"), frame("r", 2, "sealed")];

  it("orders real frames by time and leaves out 'other'", () => {
    expect(realPath(frames)).toEqual([3, 0]);
  });

  it("keeps only one source's frames for its path", () => {
    expect(sourcePath(frames, "f")).toEqual([1]);
    expect(sourcePath(frames, "t")).toEqual([]);
  });
});

describe("bridges", () => {
  it("links each teardown frame of a source to its first labelled real neighbour", () => {
    const frames = [
      frame("f", 0, "lid", [2, 1, 3]), // 2 is another film frame, 1 is real 'other', 3 is real 'lid'
      frame("r", 5, "other"),
      frame("f", 1, "lid"),
      frame("r", 9, "lid"),
      frame("f", 2, "arm", [3]),
      frame("f", 3, "build", [3]), // the build has no real counterpart: no bridge
      frame("t", 0, "lid", [3]), // another source: only in its own list
    ];
    expect(nearestReal(frames, 0)).toBe(3);
    expect(nearestReal(frames, 2)).toBeUndefined();
    expect(bridges(frames, "t")).toEqual([{ from: 6, to: 3, same: true }]);
    const list = bridges(frames, "f");
    expect(list).toEqual([
      { from: 0, to: 3, same: true },
      { from: 4, to: 3, same: false },
    ]);
    expect(bridgeShare(list)).toBe(0.5);
    expect(bridgeShare([])).toBeNull();
  });
});

describe("atTime", () => {
  const frames = [frame("r", 0, "a"), frame("r", 10, "a"), frame("r", 20, "a")];
  const path = [0, 1, 2];

  it("finds the last frame at or before the time", () => {
    expect(atTime(frames, path, -1)).toBe(0);
    expect(atTime(frames, path, 10)).toBe(1);
    expect(atTime(frames, path, 19.9)).toBe(1);
    expect(atTime(frames, path, 99)).toBe(2);
    expect(atTime(frames, [], 5)).toBe(-1);
  });
});

describe("tileOf", () => {
  it("walks rows of a sheet, then the next sheet", () => {
    const tile: [number, number, number, number] = [160, 90, 12, 22];
    expect(tileOf(0, tile)).toEqual({ sheet: 0, col: 0, row: 0 });
    expect(tileOf(13, tile)).toEqual({ sheet: 0, col: 1, row: 1 });
    expect(tileOf(264, tile)).toEqual({ sheet: 1, col: 0, row: 0 });
  });
});

describe("tileBackground", () => {
  it("shows the frame's tile of its sprite sheet at any drawn size", () => {
    const tile: [number, number, number, number] = [160, 90, 12, 22];
    // Frame 13 is column 1, row 1 of sheet 0: 1/11 and 1/21 of the way across the sheet.
    expect(tileBackground(13, tile)).toEqual({
      backgroundImage: "url(/atlas/sheet-0.webp)",
      backgroundSize: "1200% 2200%",
      backgroundPosition: `${100 / 11}% ${100 / 21}%`,
    });
    // The last tile of a sheet sits at the far corner; the next frame starts sheet 1.
    expect(tileBackground(263, tile).backgroundPosition).toBe("100% 100%");
    expect(tileBackground(264, tile).backgroundImage).toBe("url(/atlas/sheet-1.webp)");
    expect(tileBackground(264, tile).backgroundPosition).toBe("0% 0%");
  });
});

describe("previewUrl", () => {
  it("names the folder after the source", () => {
    expect(previewUrl(frame("r", 12, "lid"))).toBe("/atlas/p/real-12.webp");
    expect(previewUrl(frame("t", 4, "lid"))).toBe("/atlas/p/top-4.webp");
  });
});

describe("declutter", () => {
  it("leaves labels at heights far enough apart where they are", () => {
    const out = declutter({ a: [0, 0, 0], b: [0, 0.5, 0] }, 0.2);
    expect(out).toEqual({ a: [0, 0, 0], b: [0, 0.5, 0] });
  });

  it("pushes labels apart in height only until they clear the gap, keeping their mean height", () => {
    const out = declutter({ a: [0, 0, 0.3], b: [1, 0.05, -0.3], c: [0.4, 0, 0] }, 0.2);
    const pts = Object.values(out);
    for (let i = 0; i < pts.length; i++)
      for (let j = i + 1; j < pts.length; j++) expect(Math.abs(pts[i][1] - pts[j][1])).toBeGreaterThan(0.199);
    expect([out.a[0], out.a[2], out.b[0], out.b[2], out.c[0], out.c[2]]).toEqual([0, 0.3, 1, -0.3, 0.4, 0]);
    expect(pts.reduce((sum, q) => sum + q[1], 0) / pts.length).toBeCloseTo(0.05 / 3, 9);
  });
});
