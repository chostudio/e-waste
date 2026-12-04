import { describe, expect, it } from "vitest";
import type { ModelManifest, Vec3 } from "../api/contracts";
import { demoManifest, exampleManifest, glbParents, scenePlan, stepGraph } from "../test/fixtures";
import { add, axisAngle, rotate } from "./math";
import {
  applyRigid,
  buildModel,
  buildParts,
  centreOf,
  displayOpacity,
  explodeOffset,
  GHOST_OPACITY,
  ghostedParts,
  initialPose,
  poseAfter,
  poseDuring,
} from "./pose";

function expectVec(actual: Vec3, expected: Vec3, digits = 6) {
  actual.forEach((value, i) => expect(value, `component ${i} of [${actual}]`).toBeCloseTo(expected[i]!, digits));
}

const manifest = demoManifest();
const model = buildModel(manifest, glbParents());
const graph = stepGraph();

describe("the demo model", () => {
  it("has 29 parts and 16 steps, with a none, a rotate and a parented part", () => {
    expect(model.parts.size).toBe(29);
    expect(model.steps).toHaveLength(16);
    expect(model.steps.map((s) => s.anim.type)).toContain("none");
    expect(model.steps.map((s) => s.anim.type)).toContain("rotate");
    expect(model.parts.get("head_flex_block")?.parent).toBe("head_arm");
  });

  it("reads the same parent from the GLB node tree as the ScenePlan states", () => {
    for (const part of scenePlan().parts) {
      expect(model.parts.get(part.id)?.parent ?? null, part.id).toBe(part.parent ?? null);
    }
  });

  it("runs the manifest steps in StepGraph order with the same anim", () => {
    expect(manifest.steps.map((s) => s.id)).toEqual(graph.steps.map((s) => s.id));
    manifest.steps.forEach((step, i) => expect(step.anim).toEqual(graph.steps[i]!.anim));
  });
});

describe("pose after step k", () => {
  // The camera presets aim at the step's focus part: a teardown preset at its centre before the step (where the
  // user finds it), a build preset at its centre after the step (where it ends up). So every preset target checks
  // the cumulative pose model: translates, the none step, the rotate step, the parented part and the build moves.
  for (const which of ["fixture", "example"] as const) {
    it(`puts each step's focus part where the ${which} manifest's camera target says`, () => {
      const m: ModelManifest = which === "fixture" ? manifest : exampleManifest();
      const local = buildModel(m, glbParents());
      graph.steps.forEach((step, index) => {
        const target = m.cameras[m.steps[index]!.camera]!.target;
        const count = step.phase === "build" ? index + 1 : index;
        expectVec(centreOf(local, poseAfter(local, count), step.camera.focus), target, 3);
      });
    });
  }

  it("names build_iso_front_platter_1's target [-20, -150, 18.135] after build_01", () => {
    const index = manifest.steps.findIndex((s) => s.id === "build_01");
    expectVec(centreOf(model, poseAfter(model, index + 1), "platter_1"), [-20, -150, 18.135]);
  });

  it("moves nothing on a none step", () => {
    const before = poseAfter(model, 0);
    const after = poseAfter(model, 1); // teardown_01: none on the lid
    expect(manifest.steps[0]!.anim.type).toBe("none");
    for (const id of model.parts.keys()) expectVec(centreOf(model, after, id), centreOf(model, before, id));
  });

  it("adds a translate to where the part already is", () => {
    // teardown_07 lifts the platter 60 mm; build_01 then moves it by (0, -150, -57.83) from there.
    const home = centreOf(model, initialPose(model), "platter_1");
    expectVec(centreOf(model, poseAfter(model, 7), "platter_1"), add(home, [0, 0, 60]));
    expectVec(centreOf(model, poseAfter(model, 11), "platter_1"), add(home, [0, -150, 2.17]));
  });

  it("turns a rotate step about the part's own centre", () => {
    const index = manifest.steps.findIndex((s) => s.id === "build_04");
    const before = poseAfter(model, index);
    const after = poseAfter(model, index + 1);
    const centre = centreOf(model, before, "inv_clock_movement");
    expectVec(centreOf(model, after, "inv_clock_movement"), centre);
    // A point 10 mm along +X of the centre swings 20 degrees about +Z.
    const home = model.parts.get("inv_clock_movement")!.homeCentre;
    const probeHome = add(home, [10, 0, 0]);
    const angle = (20 * Math.PI) / 180;
    expectVec(applyRigid(after.rigid.inv_clock_movement!, probeHome), add(centre, [10 * Math.cos(angle), 10 * Math.sin(angle), 0]));
    // Nothing else moves.
    for (const id of model.parts.keys()) {
      if (id !== "inv_clock_movement") expectVec(centreOf(model, after, id), centreOf(model, before, id));
    }
  });

  it("moves a child with its parent", () => {
    // teardown_05 raises head_flex_block 2.5 mm; teardown_08 lifts its parent head_arm by (25, 20, 30).
    const home = centreOf(model, initialPose(model), "head_flex_block");
    expectVec(centreOf(model, poseAfter(model, 5), "head_flex_block"), add(home, [0, 0, 2.5]));
    expectVec(centreOf(model, poseAfter(model, 8), "head_flex_block"), add(home, [25, 20, 32.5]));
    expectVec(centreOf(model, poseAfter(model, 8), "head_arm"), [67, 47, 48.1]);
  });

  it("does not move the child's parent when only the child moves", () => {
    expectVec(centreOf(model, poseAfter(model, 5), "head_arm"), centreOf(model, initialPose(model), "head_arm"));
  });

  it("follows a parent's rotation about the parent's centre", () => {
    const m: ModelManifest = {
      ...manifest,
      steps: [{ id: "build_01", camera: "close_lid", anim: { target: "head_arm", type: "rotate", axis: [0, 0, 1], angle_deg: 90 } }],
    };
    const local = buildModel(m, { head_flex_block: "head_arm" });
    const arm = centreOf(local, initialPose(local), "head_arm");
    const block = centreOf(local, initialPose(local), "head_flex_block");
    const turned = add(arm, rotate(axisAngle([0, 0, 1], Math.PI / 2), [block[0] - arm[0], block[1] - arm[1], block[2] - arm[2]]));
    expectVec(centreOf(local, poseAfter(local, 1), "head_flex_block"), turned);
  });

  it("interpolates a running step", () => {
    const home = centreOf(model, initialPose(model), "lid");
    expectVec(centreOf(model, poseDuring(model, 1, 0.5), "lid"), add(home, [0, 0, 50])); // teardown_02: +100 mm
  });

  it("ends every inventory part in the build position", () => {
    const end = poseAfter(model, model.steps.length);
    // The baked bounding boxes are rounded to 0.0001 mm (-94.1121 for the movement's -94.112), so compare to 0.001.
    expectVec(centreOf(model, end, "inv_clock_movement"), [-20, -150, 8], 3);
    expectVec(centreOf(model, end, "inv_fender_washers"), [-20, -150, 18.135], 3);
    expectVec(centreOf(model, end, "inv_clock_hands"), [-20, -130.5, 22], 3);
    expectVec(centreOf(model, end, "inv_aa_battery"), [-8, -150, -7.25], 3);
  });
});

describe("fades", () => {
  const m: ModelManifest = {
    ...manifest,
    steps: [
      { id: "build_01", camera: "close_lid", anim: { target: "lid", type: "fade_out" } },
      { id: "build_02", camera: "close_lid", anim: { target: "inv_aa_battery", type: "fade_in" } },
    ],
  };
  const local = buildModel(m);

  it("starts a fade_in part hidden and every other part solid", () => {
    expect(initialPose(local).opacity.inv_aa_battery).toBe(0);
    expect(initialPose(local).opacity.lid).toBe(1);
  });

  it("starts the children of a fade_in part hidden too, as the step fades the whole subtree", () => {
    const parented: ModelManifest = {
      ...manifest,
      steps: [{ id: "build_01", camera: "close_lid", anim: { target: "head_arm", type: "fade_in" } }],
    };
    const withParents = buildModel(parented, glbParents());
    expect(withParents.parts.get("head_flex_block")?.parent).toBe("head_arm");
    const start = initialPose(withParents);
    expect(start.opacity.head_arm).toBe(0);
    expect(start.opacity.head_flex_block).toBe(0);
    expect(start.opacity.lid).toBe(1);
    expect(poseAfter(withParents, 1).opacity.head_flex_block).toBe(1);
  });

  it("fades out and in", () => {
    expect(poseDuring(local, 0, 0.25).opacity.lid).toBeCloseTo(0.75);
    expect(poseAfter(local, 1).opacity.lid).toBe(0);
    expect(poseDuring(local, 1, 0.5).opacity.inv_aa_battery).toBeCloseTo(0.5);
    expect(poseAfter(local, 2).opacity.inv_aa_battery).toBe(1);
  });
});

describe("explode", () => {
  it("offsets a part by its vector x 80 mm x slider", () => {
    expectVec(explodeOffset(model, "lid", 0.5), [0, 0, 40]);
    expectVec(explodeOffset(model, "base", 1), [0, 0, 0]);
    // The board is the last of the nine parts out, so it travels a ninth of the way, downwards.
    expectVec(explodeOffset(model, "pcb", 1), [0, 0, -80 / 9], 2);
  });

  it("moves a part that comes out earlier further than one that comes out later", () => {
    const rise = (id: string) => explodeOffset(model, id, 1)[2];
    // In teardown order, the parts that lift straight up; the block is a child of the arm, which leaves later.
    const order = [
      "lid",
      "head_dock",
      "vcm_top_plate",
      "head_flex_block",
      "platter_clamp",
      "platter_1",
      "vcm_magnet_bottom",
    ];
    const heights = order.map(rise);
    expect([...heights].sort((a, b) => b - a)).toEqual(heights);
    expect(new Set(heights).size).toBe(order.length);
  });

  it("adds a parent's offset to its child's", () => {
    const arm = manifest.parts.find((p) => p.id === "head_arm")!.explode_vector;
    const own = manifest.parts.find((p) => p.id === "head_flex_block")!.explode_vector;
    const total = explodeOffset(model, "head_flex_block", 1);
    expectVec(total, [(own[0] + arm[0]) * 80, (own[1] + arm[1]) * 80, (own[2] + arm[2]) * 80]);
    // The worker took the arm's share out of the block's own vector: the block's step lifts it straight up, so
    // it ends straight above its rest place, although the arm carries it sideways.
    expect(Math.hypot(total[0], total[1])).toBeLessThan(0.05);
    expect(total[2]).toBeGreaterThan(0);
    // The lid's screws and label have no vector of their own and ride with the lid.
    expectVec(explodeOffset(model, "lid_screw_1", 1), explodeOffset(model, "lid", 1));
  });
});

describe("ghosting", () => {
  const index = (id: string) => manifest.steps.findIndex((s) => s.id === id);

  const extras = ["inv_aa_battery", "inv_clock_hands", "inv_clock_movement", "inv_fender_washers"];

  it("takes the finished build to be the platter and the four extras, none of the drive's other parts", () => {
    expect([...buildParts(model)].sort()).toEqual([...extras, "platter_1"].sort());
  });

  it("counts as built so far only what the build steps up to this one handled", () => {
    expect([...buildParts(model, index("teardown_10"))]).toEqual([]);
    expect([...buildParts(model, index("build_01"))]).toEqual(["platter_1"]);
    expect([...buildParts(model, index("build_02"))].sort()).toEqual(["inv_clock_movement", "platter_1"]);
    expect(buildParts(model, index("build_05")).has("inv_aa_battery")).toBe(false);
  });

  it("ghosts nothing in the overview", () => {
    expect(ghostedParts(model, -1).size).toBe(0);
  });

  it("during the teardown, ghosts the build's extras that wait on the bench", () => {
    expect([...ghostedParts(model, 0)].sort()).toEqual(extras);
    // The platter is used by the build too, but the teardown takes it out, so it stays solid until then.
    expect(ghostedParts(model, index("teardown_03")).has("platter_1")).toBe(false);
  });

  it("ghosts the parts earlier teardown steps moved, not the none step's part", () => {
    expect([...ghostedParts(model, index("teardown_02"))].sort()).toEqual(extras);
    expect(ghostedParts(model, index("teardown_03")).has("lid")).toBe(true);
    expect(ghostedParts(model, index("teardown_03")).has("head_dock")).toBe(false);
  });

  it("never ghosts the moving part or what moves with it", () => {
    const ghosts = ghostedParts(model, index("teardown_08"));
    expect(ghosts.has("head_arm")).toBe(false);
    expect(ghosts.has("head_flex_block")).toBe(false);
    expect(ghostedParts(model, index("teardown_09")).has("head_flex_block")).toBe(true);
  });

  it("keeps a device part solid during the teardown when only a build step names it", () => {
    const steps: ModelManifest["steps"] = [
      { id: "teardown_01", camera: "close_lid", anim: { target: "lid", type: "translate", vector_mm: [0, 0, 100] } },
      { id: "build_01", camera: "close_lid", anim: { target: "base", type: "none" } },
      { id: "build_02", camera: "close_lid", anim: { target: "inv_aa_battery", type: "none" } },
    ];
    const ghosts = ghostedParts(buildModel({ ...manifest, steps }, glbParents()), 0);
    // The base is still in the device; only the battery waits on the bench.
    expect(ghosts.has("base")).toBe(false);
    expect(ghosts.has("base_wall_front")).toBe(false);
    expect([...ghosts]).toEqual(["inv_aa_battery"]);
  });

  it("in the build, ghosts everything no build step uses", () => {
    const ghosts = ghostedParts(model, index("build_01"));
    for (const id of ["base", "lid", "pcb", "torx_screwdriver", "spudger"]) expect(ghosts.has(id), id).toBe(true);
    for (const id of ["platter_1", "inv_clock_movement", "inv_clock_hands", "inv_aa_battery"]) {
      expect(ghosts.has(id), id).toBe(false);
    }
  });

  it("caps a ghost's opacity", () => {
    expect(displayOpacity(1, true)).toBe(GHOST_OPACITY);
    expect(displayOpacity(0, true)).toBe(0);
    expect(displayOpacity(1, false)).toBe(1);
  });
});
