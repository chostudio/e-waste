import { describe, expect, it } from "vitest";
import { demoManifest, stepGraph } from "../test/fixtures";
import type { Anim, Vec3 } from "../api/contracts";
import { add, type Quat, rotate } from "./math";
import { planWork, TOOL_GAP, tipSign, toolAngle, toolAxis, toolPartFor, toolWork, workSide } from "./tools";

describe("tool table", () => {
  const parts = new Set(demoManifest().parts.map((part) => part.id));

  it("maps every demo step with a tool animation to a tool part in the model", () => {
    const mapped = stepGraph()
      .steps.filter((step) => step.anim.tool_anim && step.anim.tool_anim !== "none")
      .map((step) => [step.id, toolPartFor(step.anim.tool_anim, step.tool, parts)]);
    expect(mapped).toEqual([
      ["teardown_01", "spudger"],
      ["teardown_02", "torx_screwdriver"],
      ["teardown_04", "torx_screwdriver"],
      ["teardown_05", "torx_screwdriver"],
      ["teardown_06", "torx_screwdriver"],
      ["teardown_09", "spudger"],
      ["teardown_10", "torx_screwdriver"],
    ]);
  });

  it("maps nothing without a matching row or without the part in the scene", () => {
    expect(toolPartFor("screwdriver_spin", "Phillips #1", parts)).toBeNull();
    expect(toolPartFor("spudger_pry", null, parts)).toBeNull();
    expect(toolPartFor("none", "Torx T8", parts)).toBeNull();
    expect(toolPartFor("screwdriver_spin", "TORX t6", new Set(["lid"]))).toBeNull();
  });
});

describe("tool motion", () => {
  it("spins a screwdriver about its longest axis and rocks a spudger about its middle one", () => {
    expect(toolAxis([0.027, 0.209, 0.027], "screwdriver_spin")).toEqual([0, 1, 0]);
    expect(toolAxis([0.01, 0.006, 0.12], "spudger_pry")).toEqual([1, 0, 0]);
  });

  it("starts and ends at rest", () => {
    expect(toolAngle("spudger_pry", 0)).toBeCloseTo(0);
    expect(toolAngle("spudger_pry", 1)).toBeCloseTo(0);
    expect(Math.cos(toolAngle("screwdriver_spin", 1))).toBeCloseTo(1);
    expect(toolAngle("screwdriver_spin", 0.5)).toBeGreaterThan(Math.PI);
  });
});

describe("a tool at work", () => {
  // A screwdriver along Y: a thin shaft below the middle, a thick handle above it.
  const screwdriver = [0, -0.08, 0.002, 0.002, -0.015, 0, 0.008, -0.015, 0, 0, 0.08, 0.008];
  const tipOf = (work: { position: Vec3; quaternion: Quat }, half: number): Vec3 =>
    add(rotate(work.quaternion, [0, 0, half]), work.position);

  it("finds the tip at the thin end", () => {
    expect(tipSign(screwdriver, 1)).toBe(-1);
    const turnedOver = screwdriver.map((value, i) => (i % 3 === 1 ? -value : value));
    expect(tipSign(turnedOver, 1)).toBe(1);
    // A plain bar is the same at both ends.
    expect(tipSign([-0.005, 0, -0.06, 0.005, 0, 0.06], 2)).toBe(1);
  });

  it("stands a screwdriver tip-down just above the spot", () => {
    const spot: Vec3 = [0.02, 0.026, -0.012];
    const work = toolWork("screwdriver_spin", spot, [0, 0, 1], 0.16);
    const tip = tipOf(work, 0.08);
    expect(tip[0]).toBeCloseTo(spot[0]);
    expect(tip[1]).toBeCloseTo(spot[1] + TOOL_GAP);
    expect(tip[2]).toBeCloseTo(spot[2]);
    // The handle end is straight above the tip.
    expect(work.position[1]).toBeCloseTo(spot[1] + TOOL_GAP + 0.08);
  });

  it("comes from below for a part that is reached from its underside", () => {
    const spot: Vec3 = [0.01, 0, 0];
    const work = toolWork("screwdriver_spin", spot, [0, 0, 1], 0.16, -1);
    const tip = tipOf(work, 0.08);
    expect(tip[1]).toBeCloseTo(spot[1] - TOOL_GAP);
    expect(work.position[1]).toBeCloseTo(spot[1] - TOOL_GAP - 0.08);
    expect(toolWork("spudger_pry", spot, [0, 0, 1], 0.12, -1).position[1]).toBeLessThan(spot[1]);
  });

  it("finds the tip of a tool whose mesh is not centred on its own origin", () => {
    const shifted = screwdriver.map((value, i) => (i % 3 === 0 ? value + 0.5 : value));
    expect(tipSign(shifted, 1)).toBe(-1);
  });

  it("leans a spudger in from the side with its tip on the spot", () => {
    const spot: Vec3 = [0, 0.0264, 0];
    const work = toolWork("spudger_pry", spot, [0, 0, 1], 0.12);
    tipOf(work, 0.06).forEach((value, i) => expect(value).toBeCloseTo(spot[i]!));
    expect(work.position[1]).toBeGreaterThan(spot[1]);
    expect(work.position[0]).toBeLessThan(spot[0]);
  });

  it("says where the tool's tip is in the tool's own frame, so a rocking tool can keep it still", () => {
    const work = toolWork("spudger_pry", [0, 0.0264, 0], [0, 0, -1], 0.12);
    expect(work.tip).toEqual([0, 0, -0.06]);
    add(rotate(work.quaternion, work.tip), work.position).forEach((value, i) =>
      expect(value).toBeCloseTo([0, 0.0264, 0][i]!),
    );
  });

  // The screwdriver above as the rig sees it: 160 mm along its own Y, 20 mm thick.
  const shape = { extents: [0.02, 0.16, 0.02] as Vec3, positions: screwdriver };
  const liftOut: Anim = { target: "lid", type: "translate", vector_mm: [0, 0, 100], tool_anim: "screwdriver_spin" };
  const dropOut: Anim = { target: "pcb", type: "translate", vector_mm: [0, 0, -30], tool_anim: "screwdriver_spin" };

  it("plans the work on the top face of a part that lifts out", () => {
    // A lid centred 25.35 mm up and 1.5 mm thick: its top face is at 26.1 mm.
    const work = planWork("screwdriver_spin", liftOut, [10, -20, 25.35], 0.75, shape);
    const tip = add(rotate(work.quaternion, work.tip), work.position);
    expect(tip[0]).toBeCloseTo(0.01);
    expect(tip[1]).toBeCloseTo(0.0261 + TOOL_GAP);
    expect(tip[2]).toBeCloseTo(0.02);
    expect(work.position[1]).toBeCloseTo(0.0261 + TOOL_GAP + 0.08);
    expect(work.length).toBeCloseTo(0.16);
    expect(workSide(liftOut)).toBe(1);
  });

  it("plans the work on the underside of a part that leaves downwards", () => {
    // A board 1.6 mm thick lying on z = 0.
    const work = planWork("screwdriver_spin", dropOut, [10, 0, 0.8], 0.8, shape);
    const tip = add(rotate(work.quaternion, work.tip), work.position);
    expect(tip[1]).toBeCloseTo(-TOOL_GAP);
    expect(work.position[1]).toBeCloseTo(-TOOL_GAP - 0.08);
    expect(workSide(dropOut)).toBe(-1);
    // A sideways move, a turn and a step that moves nothing are reached from above.
    expect(workSide({ target: "arm", type: "translate", vector_mm: [30, 0, 0] })).toBe(1);
    expect(workSide({ target: "arm", type: "rotate", axis: [0, 0, 1], angle_deg: 20 })).toBe(1);
    expect(workSide({ target: "lid", type: "none" })).toBe(1);
  });

  it("reaches the demo's board from below and its lid from above", () => {
    const steps = Object.fromEntries(stepGraph().steps.map((step) => [step.id, step.anim]));
    expect(workSide(steps.teardown_10!)).toBe(-1);
    expect(workSide(steps.teardown_02!)).toBe(1);
  });
});
