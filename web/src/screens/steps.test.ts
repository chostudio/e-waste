import { describe, expect, it } from "vitest";
import { stepGraph } from "../test/fixtures";
import { autoplayHoldMs, partOrigin, toolLine } from "./steps";

describe("where a part comes from", () => {
  const extras = new Set(["inv_clock_movement", "kit_nut"]);

  it("puts the build's extras and every inventory id in the user's drawer", () => {
    expect(partOrigin("inv_clock_movement", extras)).toBe("drawer");
    expect(partOrigin("kit_nut", extras)).toBe("drawer");
    expect(partOrigin("inv_clock_hands", extras)).toBe("drawer");
  });

  it("takes every other part out of the device", () => {
    expect(partOrigin("platter_1", extras)).toBe("device");
    expect(partOrigin("lid_screw_1", new Set())).toBe("device");
    expect(partOrigin("invisible_part", new Set())).toBe("device");
  });
});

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

describe("how long Play all spends on a step", () => {
  it("adds the tool's lead, the move and a hold", () => {
    expect(autoplayHoldMs(1.5, false)).toBe(3000);
    expect(autoplayHoldMs(1.5, true)).toBe(5200);
  });

  it("uses the default move time when the step gives none", () => {
    expect(autoplayHoldMs(undefined, false)).toBe(3500);
  });
});
