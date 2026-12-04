// What each finished stage found, in a few words, read from the artifacts already on the job. The recorded demo's
// ticker shows it under a done stage instead of a bare "Done". No React, so it is tested on its own.
import type { VerifiedProduct } from "../api/contracts";
import type { StatusDocument } from "../api/status";

const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

const VERDICT_TEXT: Record<VerifiedProduct["verdict"], string> = {
  match: "Model matches",
  mismatch: "Does not match",
  ambiguous: "Unclear match",
};

function deviceName(job: StatusDocument): string | undefined {
  const candidates = job.artifacts.detection_result?.payload.candidates;
  const first = candidates?.[0];
  if (!first) return undefined;
  const name = [first.brand, first.model].filter((part) => part?.trim()).join(" ") || first.category;
  return candidates.length > 1 ? `${name} and ${count(candidates.length - 1, "more", "more")}` : name;
}

function safetyResult(job: StatusDocument): string | undefined {
  const report = job.artifacts.safety_report?.payload;
  if (!report) return undefined;
  if (report.job_outcome === "blocked") return "Blocked";
  if (report.findings.length === 0) return "No hazards found";
  const notes = report.findings.filter((finding) => finding.outcome === "note").length;
  const warnings = report.findings.length - notes;
  return [warnings && count(warnings, "warning"), notes && count(notes, "note")].filter(Boolean).join(", ");
}

/** A short result line for a stage, or undefined when the job holds nothing to say (the list then shows "Done"). */
export function stageResult(stage: string, job: StatusDocument): string | undefined {
  const { artifacts } = job;
  switch (stage) {
    case "detector":
      return deviceName(job);
    case "researcher": {
      const verdict = artifacts.verified_product?.payload.verdict;
      return verdict && VERDICT_TEXT[verdict];
    }
    case "teardown": {
      const parts = artifacts.parts_list?.payload.parts;
      return parts && count(parts.length, "part");
    }
    case "safety":
      return safetyResult(job);
    case "ideator": {
      const ideas = artifacts.build_ideas?.payload.ideas;
      return ideas && count(ideas.length, "idea");
    }
    case "manual": {
      const steps = artifacts.step_graph?.payload.steps;
      return steps && count(steps.length, "step");
    }
    case "modeler": {
      const parts = artifacts.scene_plan?.payload.parts;
      return parts && count(parts.length, "part");
    }
    case "bpy_worker": {
      const steps = artifacts.model_manifest?.payload.steps;
      return steps && count(steps.length, "animated step");
    }
    default:
      return undefined;
  }
}

/** The result line of every stage of the job that has one, keyed by stage name. */
export function stageResults(job: StatusDocument): Record<string, string> {
  const results: Record<string, string> = {};
  for (const stage of job.stages) {
    const result = stageResult(stage.name, job);
    if (result) results[stage.name] = result;
  }
  return results;
}
