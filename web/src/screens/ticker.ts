// The recorded demo arrives all at once: between two pauses every stage is already done. The ticker plays those
// stages one after another, so the user sees the pipeline work. No React, so it is tested on its own.
import { STAGE_LABELS, type StageStatus } from "../api/status";

/** How long each stage shows as running, in milliseconds. */
export const TICK_MS = 650;

/** The stages still to play: done on the server, and not shown as done yet. */
export function toPlay(stages: readonly StageStatus[], shown: ReadonlySet<string>): string[] {
  return stages.filter((stage) => stage.status === "done" && !shown.has(stage.name)).map((stage) => stage.name);
}

/**
 * The stage list as the ticker shows it once `step` stages of `queue` have played: those are done, the next one
 * runs, the rest of the queue waits. Stages outside the queue keep their own status.
 */
export function tickerStages(stages: readonly StageStatus[], queue: readonly string[], step: number): StageStatus[] {
  return stages.map((stage) => {
    const at = queue.indexOf(stage.name);
    if (at < 0) return stage;
    return { ...stage, status: at < step ? "done" : at === step ? "running" : "pending" };
  });
}

/** The lead line once `step` stages of `queue` have played: the running stage, then a closing line at the end. */
export function tickerLead(queue: readonly string[], step: number, stages: readonly StageStatus[] = []): string {
  const running = queue[step];
  if (running !== undefined) return `${STAGE_LABELS[running] ?? running}...`;
  // The run pauses for the user (confirm, choose) with agents still waiting: say "Done" only when it is.
  return stages.every((stage) => stage.status === "done") ? "Done. Opening the result..." : "Your turn. Opening the next step...";
}
