import { describe, expect, it } from "vitest";
import { stepGraph } from "../test/fixtures";
import { toolLine } from "./steps";

describe("the tool line of a step", () => {
  it("names the tool and counts the screws", () => {
    expect(toolLine({ tool: "Torx T8", fasteners: 7 })).toBe("Tool: Torx T8 · 7 screws");
    expect(toolLine({ tool: "small Torx set", fasteners: 1 })).toBe("Tool: small Torx set · 1 screw");
    expect(toolLine({ tool: "spudger", fasteners: 0 })).toBe("Tool: spudger");
    expect(toolLine({ tool: "spudger" })).toBe("Tool: spudger");
  });

  it("says so when the step needs no tool", () => {
    expect(toolLine({})).toBe("By hand, no tool");
    expect(toolLine({ tool: null })).toBe("By hand, no tool");
    expect(toolLine({ tool: "  ", fasteners: 2 })).toBe("By hand · 2 screws");
  });

  it("gives every step of the demo manual a line", () => {
    const lines = stepGraph().steps.map(toolLine);
    expect(lines[1]).toBe("Tool: Torx T8 · 7 screws");
    for (const line of lines) expect(line).toMatch(/^(Tool: \S|By hand)/);
  });
});
