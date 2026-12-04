import { describe, expect, it } from "vitest";
import {
  BOTTOM_MM,
  groupLiftMm,
  HERO_LIFT_MM,
  HERO_TAGS,
  INTRO_END_S,
  introAt,
  OPEN_ORDER,
  partIdOf,
  partLiftMm,
  restY,
} from "./hero";

describe("HERO_TAGS", () => {
  it("tags only parts the drive has, with unique letters that are not the pipeline's numbers", () => {
    const ids = new Set(NODES.map(partIdOf));
    for (const tag of HERO_TAGS) expect(ids.has(tag.id)).toBe(true);
    const letters = HERO_TAGS.map((tag) => tag.letter);
    expect(new Set(letters).size).toBe(letters.length);
    for (const letter of letters) expect(letter).toMatch(/^[A-Z]$/);
  });
});

describe("restY", () => {
  it("keeps the rest height when a remount finds the node still lifted", () => {
    const node = { position: { y: 0.004 }, userData: {} };
    expect(restY(node)).toBe(0.004);
    node.position.y = 0.004 + partLiftMm("platter_1", 1) / 1000; // the first visit left it open
    expect(restY(node)).toBe(0.004);
  });
});

// The node names of web/public/hero/drive.glb.
const NODES = [
  "vD_base",
  "vD_base_detail",
  "vD_head_flex_block",
  "vD_head_arm",
  "vD_head_dock",
  "vA_pcb",
  "vD_platter_1",
  "vD_platter_clamp",
  "vD_spindle_motor",
  "vD_vcm_magnet_bottom",
  "vD_vcm_top_plate",
];

describe("partIdOf", () => {
  it("maps every hero node onto a manual part id", () => {
    expect(NODES.map(partIdOf)).toEqual([
      "base",
      "base",
      "head_flex_block",
      "head_arm",
      "head_dock",
      "pcb",
      "platter_1",
      "platter_clamp",
      "spindle_motor",
      "vcm_magnet_bottom",
      "vcm_top_plate",
    ]);
  });

  it("names a part for every lift and every opening slot", () => {
    const ids = new Set(NODES.map(partIdOf));
    for (const id of [...Object.keys(HERO_LIFT_MM), ...OPEN_ORDER]) expect(ids.has(id)).toBe(true);
    expect(new Set(OPEN_ORDER)).toEqual(new Set(Object.keys(HERO_LIFT_MM)));
  });
});

describe("the open drive stays on the bench", () => {
  it.each([0, 0.25, 0.5, 0.75, 1])("at opening %s nothing sinks below the bench", (s) => {
    const lowest = Math.min(...Object.keys(HERO_LIFT_MM).map((id) => partLiftMm(id, s)), 0);
    expect(BOTTOM_MM + lowest + groupLiftMm(s)).toBeGreaterThanOrEqual(-1e-9);
  });
});

describe("introAt", () => {
  it("starts closed, ends open, and never closes on the way", () => {
    for (const id of OPEN_ORDER) {
      expect(introAt(id, 0)).toBe(0);
      expect(introAt(id, INTRO_END_S)).toBeCloseTo(1, 9);
      let last = 0;
      for (let t = 0; t <= INTRO_END_S + 1; t += 0.05) {
        const now = introAt(id, t);
        expect(now).toBeGreaterThanOrEqual(last);
        last = now;
      }
    }
  });

  it("leaves parts that do not open at rest", () => {
    expect(introAt("base", INTRO_END_S)).toBe(0);
  });
});
