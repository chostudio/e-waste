// The demo job replays a recorded path: at each pause it accepts only its recorded_inputs, in order, unchanged
// (web-client requirement 14). This finds the next one to offer.
import type { RecordedInput, StatusDocument } from "./status";

/** Which pause states accept each endpoint (backend/jobs/views.py, PAUSE_ENDPOINTS). */
export const ACCEPTED_AT: Record<string, readonly string[]> = {
  "/inventory": ["awaiting_product_confirm", "awaiting_build_choice"],
  "/confirm": ["awaiting_product_confirm"],
  "/choose": ["awaiting_build_choice"],
};

/** States in which the product is not yet confirmed. */
const BEFORE_CONFIRM: ReadonlySet<string> = new Set([
  "uploaded",
  "extracting_frames",
  "detecting",
  "researching",
  "awaiting_product_confirm",
]);

/** Structural equality for JSON values; key order does not matter (Postgres JSONB reorders keys). */
export function jsonEqual(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (typeof a !== "object" || typeof b !== "object" || a === null || b === null) return false;
  if (Array.isArray(a) !== Array.isArray(b)) return false;
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.length === b.length && a.every((item, i) => jsonEqual(item, b[i]));
  }
  const ra = a as Record<string, unknown>;
  const rb = b as Record<string, unknown>;
  const keys = Object.keys(ra);
  return keys.length === Object.keys(rb).length && keys.every((key) => key in rb && jsonEqual(ra[key], rb[key]));
}

/** Whether the job already shows the effect of this recorded input. */
export function isApplied(entry: RecordedInput, job: StatusDocument): boolean {
  switch (entry.endpoint) {
    case "/inventory":
      return jsonEqual(job.artifacts.user_inventory?.payload, entry.body);
    case "/confirm":
      return !BEFORE_CONFIRM.has(job.status);
    case "/choose":
      return job.artifacts.chosen_build !== undefined;
    default:
      return false;
  }
}

/** The recorded input to post now: the first one not yet applied, if the job's current pause accepts it. */
export function nextRecordedInput(job: StatusDocument): RecordedInput | null {
  for (const entry of job.recorded_inputs ?? []) {
    if (isApplied(entry, job)) continue;
    return ACCEPTED_AT[entry.endpoint]?.includes(job.status) ? entry : null;
  }
  return null;
}

/** States in which the job is still on its way to the product pause. */
const WORKING_BEFORE_CONFIRM: ReadonlySet<string> = new Set(["uploaded", "extracting_frames", "detecting", "researching"]);

/**
 * The confirm screen's one tap sends the recorded inventory, then the confirmation. Once the first send is over:
 * "send" the confirmation when the job accepts it, "wait" while the job is still working, and "drop" the rest in
 * every other case (the inventory did not go and the banner says why, the job stopped, or it is already past).
 */
export function confirmFollowUp(job: StatusDocument): "send" | "wait" | "drop" {
  if (nextRecordedInput(job)?.endpoint === "/confirm") return "send";
  return WORKING_BEFORE_CONFIRM.has(job.status) ? "wait" : "drop";
}
