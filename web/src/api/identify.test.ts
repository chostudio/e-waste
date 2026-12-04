import { describe, expect, it } from "vitest";
import { identifyInput, modelTextProblem } from "./identify";

describe("typed model number", () => {
  it("accepts 3 to 80 printable characters once stripped (identify 3.2, 5.2)", () => {
    expect(modelTextProblem("abc")).toBeNull();
    expect(modelTextProblem("  WD Caviar AC28400  ")).toBeNull();
    expect(modelTextProblem("x".repeat(80))).toBeNull();
  });

  it("refuses text that is too short, too long, or not printable", () => {
    expect(modelTextProblem("  ab ")).not.toBeNull();
    expect(modelTextProblem("x".repeat(81))).not.toBeNull();
    expect(modelTextProblem("AC\n28400")).not.toBeNull();
    expect(modelTextProblem("AC\t28400")).not.toBeNull();
    expect(modelTextProblem("!!!!")).not.toBeNull();
  });

  it("posts the stripped text to /identify (identify 5.4)", () => {
    expect(identifyInput("  AC28400 ")).toEqual({ endpoint: "/identify", body: { model_text: "AC28400" } });
  });
});
