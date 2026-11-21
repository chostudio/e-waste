import { describe, expect, it } from "vitest";
import type { ModelManifest } from "../api/contracts";
import { demoManifest, glbParents } from "../test/fixtures";
import { quatToScene, toScene } from "./coords";
import { buildStepClip, type SceneHome } from "./clip";
import { add, axisAngle, IDENTITY } from "./math";
import { bboxCentre, buildModel, type Model } from "./pose";

const manifest = demoManifest();

function homesOf(m: ModelManifest): Record<string, SceneHome> {
  return Object.fromEntries(m.parts.map((part) => [part.id, { position: toScene(bboxCentre(part)), quaternion: IDENTITY }]));
}

function clipFor(model: Model, stepId: string, m: ModelManifest = manifest, meshes: Record<string, string[]> = {}) {
  const index = m.steps.findIndex((s) => s.id === stepId);
  return buildStepClip({
    model,
    index,
    homes: homesOf(m),
    nodeName: (id) => id,
    meshNames: (id) => meshes[id] ?? [`${id}_mesh`],
  });
}

const first = (values: ArrayLike<number>, size: number) => Array.from(values).slice(0, size);
const last = (values: ArrayLike<number>, size: number) => Array.from(values).slice(-size);

function expectClose(actual: number[], expected: readonly number[]) {
  actual.forEach((value, i) => expect(value).toBeCloseTo(expected[i]!, 6));
}

const model = buildModel(manifest, glbParents());

describe("step clips", () => {
  it("translate: a position track from the pose before to the pose after", () => {
    const clip = clipFor(model, "teardown_02");
    expect(clip.duration).toBe(2);
    expect(clip.tracks.map((t) => t.name)).toEqual(["lid.position"]);
    const track = clip.tracks[0]!;
    const lid = bboxCentre(manifest.parts.find((p) => p.id === "lid")!);
    expectClose(first(track.values, 3), toScene(lid));
    expectClose(last(track.values, 3), toScene(add(lid, [0, 0, 100])));
    expect(track.times[0]).toBe(0);
    expect(track.times[track.times.length - 1]).toBeCloseTo(2);
  });

  it("translate of a parent: the child gets a track too", () => {
    const names = clipFor(model, "teardown_08").tracks.map((t) => t.name);
    expect(names).toEqual(["head_arm.position", "head_flex_block.position"]);
  });

  it("rotate: a quaternion track from no turn to the full turn", () => {
    const clip = clipFor(model, "build_04");
    expect(clip.tracks.map((t) => t.name)).toEqual(["inv_clock_movement.quaternion"]);
    const track = clip.tracks[0]!;
    expectClose(first(track.values, 4), IDENTITY);
    expectClose(last(track.values, 4), quatToScene(axisAngle([0, 0, 1], (20 * Math.PI) / 180)));
  });

  it("none: no track for the part, only the tool's", () => {
    expect(clipFor(model, "teardown_01").tracks).toHaveLength(0);
    const index = manifest.steps.findIndex((s) => s.id === "teardown_01");
    const withTool = buildStepClip({
      model,
      index,
      homes: homesOf(manifest),
      nodeName: (id) => id,
      meshNames: (id) => [`${id}_mesh`],
      tool: { partId: "spudger", anim: "spudger_pry", axisLocal: [1, 0, 0] },
    });
    expect(withTool.duration).toBe(1.5);
    expect(withTool.tracks.map((t) => t.name)).toEqual(["spudger.quaternion"]);
    const track = withTool.tracks[0]!;
    expectClose(first(track.values, 4), IDENTITY);
    expectClose(last(track.values, 4), IDENTITY);
  });

  it("a screwdriver spin turns whole turns, so it ends where it started", () => {
    const index = manifest.steps.findIndex((s) => s.id === "teardown_02");
    const clip = buildStepClip({
      model,
      index,
      homes: homesOf(manifest),
      nodeName: (id) => id,
      meshNames: (id) => [`${id}_mesh`],
      tool: { partId: "torx_screwdriver", anim: "screwdriver_spin", axisLocal: [0, 1, 0] },
    });
    const track = clip.tracks.find((t) => t.name === "torx_screwdriver.quaternion")!;
    const end = last(track.values, 4);
    // q and -q are the same rotation.
    expect(Math.abs(end[3]!)).toBeCloseTo(1, 6);
  });

  for (const type of ["fade_out", "fade_in"] as const) {
    it(`${type}: an opacity track`, () => {
      const m: ModelManifest = { ...manifest, steps: [{ id: "build_01", camera: "close_lid", anim: { target: "lid", type, duration_s: 1 } }] };
      const clip = clipFor(buildModel(m), "build_01", m);
      expect(clip.tracks.map((t) => t.name)).toEqual(["lid_mesh.material.opacity"]);
      const track = clip.tracks[0]!;
      expect(track.values[0]).toBe(type === "fade_out" ? 1 : 0);
      expect(track.values[track.values.length - 1]).toBe(type === "fade_out" ? 0 : 1);
    });
  }

  it("fade: one opacity track per mesh when the part's node is a group of meshes", () => {
    const m: ModelManifest = {
      ...manifest,
      steps: [{ id: "build_01", camera: "close_lid", anim: { target: "lid", type: "fade_out", duration_s: 1 } }],
    };
    const clip = clipFor(buildModel(m), "build_01", m, { lid: ["mesh-a", "mesh-b"] });
    expect(clip.tracks.map((t) => t.name)).toEqual(["mesh-a.material.opacity", "mesh-b.material.opacity"]);
    expect(clip.tracks.every((t) => t.values[t.values.length - 1] === 0)).toBe(true);
  });
});
