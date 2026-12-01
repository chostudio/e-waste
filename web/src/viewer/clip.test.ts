import { describe, expect, it } from "vitest";
import type { ModelManifest, Vec3 } from "../api/contracts";
import { demoManifest, glbParents } from "../test/fixtures";
import { quatToScene, toScene } from "./coords";
import { buildStepClip, type SceneHome, TOOL_TIME_S, TOOL_TRAVEL, toolAway } from "./clip";
import { add, axisAngle, IDENTITY, type Quat, rotate } from "./math";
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
    // The lid, and what rides on it: its label and seven screw heads.
    const names = clip.tracks.map((t) => t.name);
    expect(names).toHaveLength(9);
    expect(names).toEqual(expect.arrayContaining(["lid.position", "lid_label.position", "lid_screw_hidden.position"]));
    const track = clip.tracks.find((t) => t.name === "lid.position")!;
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

  it("a tool with a place to work goes there, works and comes back before the part moves", () => {
    const index = manifest.steps.findIndex((s) => s.id === "teardown_02");
    const homes = homesOf(manifest);
    const work = { position: [0.02, 0.2, -0.01] as Vec3, quaternion: axisAngle([1, 0, 0], Math.PI / 2) };
    const clip = buildStepClip({
      model,
      index,
      homes,
      nodeName: (id) => id,
      meshNames: (id) => [`${id}_mesh`],
      tool: { partId: "torx_screwdriver", anim: "screwdriver_spin", axisLocal: [0, 1, 0], work },
    });
    expect(clip.duration).toBeCloseTo(TOOL_TIME_S + 2);

    const at = (track: { times: ArrayLike<number>; values: ArrayLike<number> }, time: number, size: number) => {
      const times = Array.from(track.times);
      const nearest = times.reduce((best, each, i) => (Math.abs(each - time) < Math.abs(times[best]! - time) ? i : best), 0);
      return Array.from(track.values).slice(nearest * size, nearest * size + size);
    };
    const travel = clip.tracks.find((t) => t.name === "torx_screwdriver.position")!;
    const rest = homes.torx_screwdriver!.position;
    expectClose(first(travel.values, 3), rest);
    expectClose(at(travel, TOOL_TIME_S / 2, 3), work.position);
    expectClose(last(travel.values, 3), rest);
    expect(travel.times[travel.times.length - 1]).toBeCloseTo(TOOL_TIME_S);
    const turn = clip.tracks.find((t) => t.name === "torx_screwdriver.quaternion")!;
    expectClose(first(turn.values, 4), IDENTITY);
    expectClose(last(turn.values, 4), IDENTITY);

    // The lid waits for the tool, then lifts by the step's own 100 mm.
    const lid = clip.tracks.find((t) => t.name === "lid.position")!;
    const lidHome = toScene(bboxCentre(manifest.parts.find((p) => p.id === "lid")!));
    expectClose(at(lid, TOOL_TIME_S, 3), lidHome);
    expectClose(last(lid.values, 3), toScene(add(bboxCentre(manifest.parts.find((p) => p.id === "lid")!), [0, 0, 100])));
  });

  it("a rocking tool keeps its tip on the spot", () => {
    const index = manifest.steps.findIndex((s) => s.id === "teardown_01");
    const tip: Vec3 = [0, 0, 0.06];
    const work = { position: [0.05, 0.05, 0] as Vec3, quaternion: axisAngle([0, 0, 1], -0.4), tip };
    const clip = buildStepClip({
      model,
      index,
      homes: homesOf(manifest),
      nodeName: (id) => id,
      meshNames: (id) => [`${id}_mesh`],
      tool: { partId: "spudger", anim: "spudger_pry", axisLocal: [1, 0, 0], work },
    });
    const travel = clip.tracks.find((t) => t.name === "spudger.position")!;
    const turn = clip.tracks.find((t) => t.name === "spudger.quaternion")!;
    const spot = add(rotate(work.quaternion, tip), work.position);
    let rocked = 0;
    travel.times.forEach((time, i) => {
      if (toolAway(time, TOOL_TIME_S) < 1) return;
      const position = Array.from(travel.values).slice(i * 3, i * 3 + 3) as Vec3;
      const quaternion = Array.from(turn.values).slice(i * 4, i * 4 + 4) as Quat;
      expectClose(add(rotate(quaternion, tip), position), spot);
      rocked = Math.max(rocked, Math.abs(quaternion[3] - work.quaternion[3]));
    });
    // It does rock: without that the test would pass for a tool that only stands there.
    expect(rocked).toBeGreaterThan(1e-3);
  });

  it("a tool is away from its rest place by a share that rises to 1, holds and falls back", () => {
    expect(toolAway(0, 2)).toBe(0);
    expect(toolAway(2, 2)).toBe(0);
    expect(toolAway(1, 2)).toBe(1);
    expect(toolAway(2 * TOOL_TRAVEL, 2)).toBeCloseTo(1);
    expect(toolAway(TOOL_TRAVEL, 2)).toBeCloseTo(0.5);
    expect(toolAway(2 - TOOL_TRAVEL, 2)).toBeCloseTo(0.5);
    // Past the tool's time, and for a step with no tool time at all, it is at rest.
    expect(toolAway(5, 2)).toBe(0);
    expect(toolAway(1, 0)).toBe(0);
  });

  it("a tool that is the step's own target, or is not in the scene, gets no track", () => {
    const index = manifest.steps.findIndex((s) => s.id === "teardown_02");
    const work = { position: [0, 0, 0] as Vec3, quaternion: IDENTITY };
    const play = (partId: string) =>
      buildStepClip({
        model,
        index,
        homes: homesOf(manifest),
        nodeName: (id) => id,
        meshNames: (id) => [`${id}_mesh`],
        tool: { partId, anim: "screwdriver_spin", axisLocal: [0, 1, 0], work },
      });
    expect(play("lid").duration).toBe(2);
    expect(play("no_such_tool").duration).toBe(2);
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
