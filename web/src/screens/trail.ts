// The three-step trail at the top of a job's screens: where the user is between the first answer and the
// manual. No React, so it is tested on its own.
import type { JobStatus } from "../api/status";

export const TRAIL = ["Confirm", "Choose", "Build"] as const;
export type TrailStep = 0 | 1 | 2;

const STEP_OF: Record<JobStatus, TrailStep | null> = {
  uploaded: 0,
  extracting_frames: 0,
  detecting: 0,
  researching: 0,
  awaiting_product_confirm: 0,
  tearing_down: 1,
  safety_review: 1,
  ideating: 1,
  awaiting_build_choice: 1,
  writing_manual: 2,
  modeling: 2,
  ready: 2,
  blocked: null,
  failed: null,
};

/** The trail step a job status belongs to, or null for a job that stopped or a status this client does not know. */
export function trailStep(status: string): TrailStep | null {
  return (STEP_OF as Record<string, TrailStep | null | undefined>)[status] ?? null;
}
