import { describe, expect, it } from "vitest";
import { demoManifest, stepGraph } from "../test/fixtures";
import { toolAngle, toolAxis, toolPartFor } from "./tools";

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
