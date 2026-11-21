// One-tap deletion (web-client requirement 13): which screens offer it, and with what words. Every screen of the
// user's own job offers it, from the first upload byte on, because the consent screen promises it. The demo job
// holds no video and is deleted after 24 hours anyway, so it keeps its one button on the failed screen.
import type { UploadPhase } from "../upload/flow";
import type { Screen } from "./polling";

export const DELETE_OWN_JOB = "Delete this job and its video";
export const DELETE_DEMO_JOB = "Delete this job";

/** The delete button a job screen shows, or null for none. */
export function deleteOffer(screen: Screen, replay: boolean): string | null {
  if (!replay) return DELETE_OWN_JOB;
  return screen === "failed" ? DELETE_DEMO_JOB : null;
}

/** The delete button an upload screen shows: once a job exists, until the client follows it as a job. */
export function uploadDeleteOffer(phase: UploadPhase): string | null {
  switch (phase.step) {
    case "uploading":
    case "starting":
      return DELETE_OWN_JOB;
    case "stopped":
      return phase.jobId ? DELETE_OWN_JOB : null;
    default:
      return null;
  }
}
