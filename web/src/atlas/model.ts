// The frame atlas: what scripts/atlas/build.py writes to public/atlas/atlas.json, and the small pure helpers the
// page needs. Kept free of React and three.js so the tests run in plain Node.

export type Vec3 = [number, number, number];

/** "r" the real teardown clip, "f" our Blender film as cut (close-ups), "t" the same scene rendered from above. */
export type Source = "r" | "f" | "t";

export interface AtlasFrame {
  s: Source;
  /** Frame number within its source. */
  i: number;
  /** Seconds into its source; our film and the top view share the film's timeline. */
  t: number;
  /** Stage set by hand from the video timeline, or "other" (intro, outro, cut-aways). */
  st: string;
  /** Position on the 3D map, about -1..1. */
  p: Vec3;
  /** Real frames: nearest frames by cosine (indices into frames), real frames less than 8 s apart left out. Our
   * frames: their nearest labelled real frames, the ones that vote. */
  nb: number[];
  sim: number[];
  /** The stage most of the 10 nearest labelled real frames show, and how many of them show it. */
  vote: string;
  votes: number;
}

export interface Closeness {
  /** Share of the real neighbours of our teardown frames that show the same stage. */
  bridge: number;
  /** Share of all neighbours of our teardown frames that are real frames. */
  mixing: number;
}

export interface Atlas {
  model: string;
  variant: "raw" | "centred" | "coral";
  scores: { real_acc: number; film?: Closeness; top?: Closeness };
  k: number;
  tile: [number, number, number, number];
  sheets: number;
  stages: { id: string; name: string }[];
  labels: Record<string, Vec3>;
  note: string;
  credit: { title: string; author: string; url: string; licence: string };
  frames: AtlasFrame[];
}

/** One colour per stage, dark enough to read on the light paper. The orange stays the page's own mark. */
export const STAGE_COLOURS: Record<string, string> = {
  sealed: "#2f62c8",
  lid: "#0f8a7e",
  arm: "#c2410c",
  platter: "#6d3fc8",
  board: "#4a7d14",
  build: "#c02a6c",
  clock: "#3a3d45",
  other: "#8a8d94",
};

export const TEARDOWN = new Set(["sealed", "lid", "arm", "platter", "board"]);

export function stageColour(stage: string): string {
  return STAGE_COLOURS[stage] ?? STAGE_COLOURS.other;
}

export function stageName(atlas: Atlas, stage: string): string {
  return atlas.stages.find((s) => s.id === stage)?.name ?? "Other";
}

/** 75.4 -> "1:15". */
export function clock(seconds: number): string {
  const whole = Math.floor(seconds);
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

/** Real frames in time order, without the intro, outro and cut-aways: the path the teardown takes. */
export function realPath(frames: readonly AtlasFrame[]): number[] {
  return frames
    .map((f, k) => ({ f, k }))
    .filter(({ f }) => f.s === "r" && f.st !== "other")
    .sort((a, b) => a.f.t - b.f.t)
    .map(({ k }) => k);
}

/** The frames of one of our sources in time order. */
export function sourcePath(frames: readonly AtlasFrame[], source: Source): number[] {
  return frames
    .map((f, k) => ({ f, k }))
    .filter(({ f }) => f.s === source)
    .sort((a, b) => a.f.t - b.f.t)
    .map(({ k }) => k);
}

/** A frame's nearest labelled real frame, or undefined when none of its kept neighbours is one. */
export function nearestReal(frames: readonly AtlasFrame[], k: number): number | undefined {
  return frames[k].nb.find((j) => frames[j]?.s === "r" && frames[j]?.st !== "other");
}

export interface Bridge {
  from: number;
  to: number;
  same: boolean;
}

/** For each teardown frame of `source`, its nearest labelled real frame and whether the two show the same stage. */
export function bridges(frames: readonly AtlasFrame[], source: Source): Bridge[] {
  const out: Bridge[] = [];
  frames.forEach((f, k) => {
    if (f.s !== source || !TEARDOWN.has(f.st)) return;
    const to = nearestReal(frames, k);
    if (to !== undefined) out.push({ from: k, to, same: frames[to].st === f.st });
  });
  return out;
}

/** The share of bridges that land on the same stage, 0..1; null when there are none. */
export function bridgeShare(list: readonly { same: boolean }[]): number | null {
  if (list.length === 0) return null;
  return list.filter((b) => b.same).length / list.length;
}

/** The index in `path` whose frame time is the last one at or before `t`; 0 before the first. */
export function atTime(frames: readonly AtlasFrame[], path: readonly number[], t: number): number {
  let lo = 0;
  let hi = path.length - 1;
  if (hi < 0) return -1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (frames[path[mid]].t <= t) lo = mid;
    else hi = mid - 1;
  }
  return lo;
}

/** Where tile `k` of the frame list sits: which sheet, and its column and row there. */
export function tileOf(k: number, tile: Atlas["tile"]): { sheet: number; col: number; row: number } {
  const [, , cols, rows] = tile;
  const per = cols * rows;
  const within = k % per;
  return { sheet: Math.floor(k / per), col: within % cols, row: Math.floor(within / cols) };
}

/** CSS that paints frame `k`'s tile from its sprite sheet, at whatever size the element is drawn. The sheets are
 * already loaded for the map, so a picture shows this tile at once while its own preview file is still on the way. */
export function tileBackground(
  k: number,
  tile: Atlas["tile"],
): { backgroundImage: string; backgroundSize: string; backgroundPosition: string } {
  const [, , cols, rows] = tile;
  const { sheet, col, row } = tileOf(k, tile);
  const at = (n: number, of: number) => (of > 1 ? (n * 100) / (of - 1) : 0);
  return {
    backgroundImage: `url(/atlas/sheet-${sheet}.webp)`,
    backgroundSize: `${cols * 100}% ${rows * 100}%`,
    backgroundPosition: `${at(col, cols)}% ${at(row, rows)}%`,
  };
}

const FOLDERS: Record<Source, string> = { r: "real", f: "film", t: "top" };

/** The preview picture of a frame. */
export function previewUrl(frame: AtlasFrame): string {
  return `/atlas/p/${FOLDERS[frame.s]}-${frame.i}.webp`;
}

/** What a source is called on the page. */
export const SOURCE_NAMES: Record<Source, string> = {
  r: "Real teardown",
  f: "Our film, close-ups",
  t: "Our scene, seen from above",
};

/**
 * Spread label anchors apart in height so that no two sit closer than `gap` in y: a few rounds of pushing each
 * overlapping pair up and down. Height only, because the map turns about its vertical axis: two labels at different
 * heights never cross on screen at any angle, while a gap across the floor closes whenever they line up in depth.
 */
export function declutter(points: Record<string, Vec3>, gap: number, rounds = 40): Record<string, Vec3> {
  const ids = Object.keys(points);
  const at = ids.map((id) => [...points[id]] as Vec3);
  for (let r = 0; r < rounds; r++) {
    let moved = false;
    for (let a = 0; a < at.length; a++) {
      for (let b = a + 1; b < at.length; b++) {
        const dy = at[b][1] - at[a][1];
        if (Math.abs(dy) >= gap) continue;
        const up = dy >= 0 ? 1 : -1;
        const push = (gap - Math.abs(dy)) / 2;
        at[a][1] -= up * push;
        at[b][1] += up * push;
        moved = true;
      }
    }
    if (!moved) break;
  }
  return Object.fromEntries(ids.map((id, n) => [id, at[n]]));
}
