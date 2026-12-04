import { describe, expect, it } from "vitest";
import type { SafetyReport } from "../api/contracts";
import { exampleManifest, scenePlan, statusDoc } from "../test/fixtures";
import { stageResult, stageResults } from "./stageResult";

/** The recorded HDD demo once the model is built: every artifact of the example chain on the job. */
function demoJob() {
  const job = statusDoc("ready", [
    "detection_result",
    "verified_product",
    "parts_list",
    "safety_report",
    "user_inventory",
    "build_ideas",
    "chosen_build",
    "step_graph",
  ]);
  job.artifacts.scene_plan = { version: 1, payload: scenePlan() };
  job.artifacts.model_manifest = { version: 1, payload: exampleManifest() };
  const names = ["media", "detector", "researcher", "teardown", "safety", "ideator", "manual", "modeler", "bpy_worker"];
  job.stages = names.map((name) => ({ name, status: "done" as const }));
  return job;
}

function withSafety(report: Partial<SafetyReport>) {
  const job = demoJob();
  const stored = job.artifacts.safety_report!;
  job.artifacts.safety_report = { ...stored, payload: { ...stored.payload, ...report } };
  return job;
}

describe("what each stage of the recorded demo found", () => {
  it("names the device, the verdict and the counts the stages produced", () => {
    expect(stageResults(demoJob())).toEqual({
      detector: "Western Digital WD5000AAKX",
      researcher: "Model matches",
      teardown: "11 parts",
      safety: "2 warnings, 5 notes",
      ideator: "3 ideas",
      manual: "16 steps",
      modeler: "29 parts",
      bpy_worker: "16 animated steps",
    });
  });

  it("has nothing to say about reading the video, so that row keeps Done", () => {
    expect(stageResult("media", demoJob())).toBeUndefined();
    expect(stageResult("not_a_stage", demoJob())).toBeUndefined();
  });

  it("says nothing for a stage whose artifact is not on the job yet", () => {
    const job = statusDoc("researching", ["detection_result"]);
    for (const stage of ["researcher", "teardown", "safety", "ideator", "manual", "modeler", "bpy_worker"]) {
      expect(stageResult(stage, job)).toBeUndefined();
    }
    expect(stageResult("detector", job)).toBe("Western Digital WD5000AAKX");
  });
});

describe("the safety check's result", () => {
  const note = {
    target: "device",
    hazard_class: "data_bearing_media",
    outcome: "note",
    required_step: "Wipe or destroy the platters",
    origin: "rule",
  } as const;

  it("counts one note in the singular and leaves out a count of zero", () => {
    expect(stageResult("safety", withSafety({ findings: [note] }))).toBe("1 note");
    expect(stageResult("safety", withSafety({ findings: [{ ...note, outcome: "warn" }] }))).toBe("1 warning");
  });

  it("says so when it found nothing, and when it stopped the job", () => {
    expect(stageResult("safety", withSafety({ findings: [] }))).toBe("No hazards found");
    expect(stageResult("safety", withSafety({ job_outcome: "blocked" }))).toBe("Blocked");
  });
});

describe("the device the detector found", () => {
  it("falls back to the category without a brand or model, and counts the other candidates", () => {
    const job = demoJob();
    job.artifacts.detection_result!.payload.candidates = [
      { brand: null, model: " ", category: "3.5in SATA hard drive", evidence: ["shape"] },
      { brand: "Seagate", category: "3.5in SATA hard drive", evidence: ["logo"] },
    ];
    expect(stageResult("detector", job)).toBe("3.5in SATA hard drive and 1 more");
  });
});
