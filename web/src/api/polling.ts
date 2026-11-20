// When the client polls a job, and which screen a job status shows (web-client requirement 3).
import type { JobStatus } from "./status";

export const POLL_INTERVAL_MS = 2000;
/** After a failed request, wait one more interval per failure, up to this many intervals. */
export const MAX_BACKOFF_INTERVALS = 5;

export const PAUSE_STATES: ReadonlySet<string> = new Set<JobStatus>(["awaiting_product_confirm", "awaiting_build_choice"]);
export const TERMINAL_STATES: ReadonlySet<string> = new Set<JobStatus>(["ready", "blocked", "failed"]);

/** Poll while the job runs; stop at a human pause and at ready, blocked or failed. */
export function shouldPoll(status: string): boolean {
  return !PAUSE_STATES.has(status) && !TERMINAL_STATES.has(status);
}

/**
 * Milliseconds until the next poll, or null to stop. `failures` counts the requests in a row that got no
 * status document (network error or 5xx); the client keeps trying, more slowly.
 */
export function nextPollDelay(status: string, failures = 0): number | null {
  if (!shouldPoll(status)) return null;
  return POLL_INTERVAL_MS * Math.min(failures + 1, MAX_BACKOFF_INTERVALS);
}

export type Screen = "progress" | "confirm" | "ideas" | "manual" | "blocked" | "failed";

export function screenFor(status: string): Screen {
  switch (status) {
    case "awaiting_product_confirm":
      return "confirm";
    case "awaiting_build_choice":
      return "ideas";
    case "ready":
      return "manual";
    case "blocked":
      return "blocked";
    case "failed":
      return "failed";
    default:
      return "progress";
  }
}
