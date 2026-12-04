import { describe, expect, it } from "vitest";
import type { Candidate } from "./confirm";
import { candidatesToShow, confidenceWord, liveConfirmBody, needsLabelHelp } from "./confirm";
import { readJson } from "../test/fixtures";
import type { DetectionResult } from "./contracts";

const candidate = (model: string): Candidate => ({ brand: "Acme", model, category: "3.5in SATA hard drive", evidence: ["label"] });
const four = [candidate("A"), candidate("B"), candidate("C"), candidate("D")];

describe("product candidates", () => {
  it("shows only the verified candidate at 0.8 or more", () => {
    expect(candidatesToShow(four, 0.8, 2).map((c) => c.index)).toEqual([2]);
  });

  it("shows the top 3 below 0.8", () => {
    expect(candidatesToShow(four, 0.79, 2).map((c) => c.index)).toEqual([0, 1, 2]);
  });

  it("asks for a label photo or model number below 0.5", () => {
    expect(needsLabelHelp(0.49)).toBe(true);
    expect(needsLabelHelp(0.5)).toBe(false);
    expect(needsLabelHelp(undefined)).toBe(true);
  });

  it("shows the demo drive's one candidate at its 0.7 confidence", () => {
    const detection = readJson<DetectionResult>("schemas/examples/hdd_demo/detection_result.json");
    expect(candidatesToShow(detection.candidates, 0.7, 0).map((c) => c.candidate.model)).toEqual(["WD5000AAKX"]);
    expect(needsLabelHelp(0.7)).toBe(false);
  });
});

describe("the confidence as a word", () => {
  it("is high from 0.8, medium from 0.5, low below and when missing", () => {
    expect(confidenceWord(0.95)).toBe("high");
    expect(confidenceWord(0.8)).toBe("high");
    expect(confidenceWord(0.79)).toBe("medium");
    expect(confidenceWord(0.5)).toBe("medium");
    expect(confidenceWord(0.49)).toBe("low");
    expect(confidenceWord(undefined)).toBe("low");
  });
});

describe("the live confirmation body (teardown requirement 9.6)", () => {
  const options = [{ category: "game_controller", label: "Game controller" }];
  const match = (kind: "unique" | "tie" | "none", template: string | null = null) => ({
    candidate_index: 1,
    category: "x",
    match: kind,
    template_category: template,
    options,
  });

  it("posts the candidate alone on a unique match", () => {
    expect(liveConfirmBody(match("unique", "game_controller"), 1, null)).toEqual({ candidate_index: 1 });
  });

  it("needs a pick on a tie or no match, and posts it with the candidate", () => {
    expect(liveConfirmBody(match("none"), 1, null)).toBeNull();
    expect(liveConfirmBody(match("tie"), 1, "none")).toEqual({ candidate_index: 1, template_category: "none" });
  });

  it("posts nothing without the matcher's answer", () => {
    expect(liveConfirmBody(undefined, 0, null)).toBeNull();
  });
});
