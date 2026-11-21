// What happens to the job the client leaves, and to a job stored in this tab that is not open. The job id is the
// only handle to the user's own video, so forgetting it without deleting the job leaves frames on the server that
// nobody can delete.
import { ApiError } from "./client";

/** A job stored in this tab (sessionStorage) that no screen is showing. */
export interface SavedJob {
  id: string;
  /** The last try to reopen it did not reach the server. */
  failed: boolean;
}

/**
 * "forget": the demo job holds no video, so the client just drops it. "delete": the user's own job is deleted
 * first. "keep": the user's own job stays on the server and its id stays stored, so the start screen can offer
 * to reopen or delete it.
 */
export type LeaveAction = "forget" | "delete" | "keep";

/** `keepResult` is true where the user may want the job back, such as Exit on the finished manual. */
export function leaveAction(replay: boolean, keepResult: boolean): LeaveAction {
  if (replay) return "forget";
  return keepResult ? "keep" : "delete";
}

export const BACK_TO_START = "Back to start";
export const DELETE_AND_GO_BACK = "Delete and go back";

/** The label of a button that leaves a job screen without keeping the job. */
export function backLabel(replay: boolean): string {
  return replay ? BACK_TO_START : DELETE_AND_GO_BACK;
}

/** The job id kept in this tab, and whether it is the demo job: the demo holds no video and is never "saved". */
export interface StoredJob {
  id: string;
  demo: boolean;
}

export function encodeStored(job: StoredJob): string {
  return JSON.stringify(job);
}

/** Reads what encodeStored wrote, or a bare id as an earlier version stored it (the user's own job). */
export function decodeStored(raw: string | null): StoredJob | null {
  if (!raw) return null;
  if (!raw.startsWith("{")) return { id: raw, demo: false };
  try {
    const value: unknown = JSON.parse(raw);
    if (typeof value === "object" && value !== null) {
      const { id, demo } = value as { id?: unknown; demo?: unknown };
      if (typeof id === "string" && id) return { id, demo: demo === true };
    }
  } catch {
    // unusable: no job
  }
  return null;
}

/**
 * Reopening the stored job: "gone" when the server says it does not exist, otherwise it may be a network blip.
 * A demo job that cannot be reached is "drop": it holds nothing to keep or delete, so the client forgets it.
 */
export function restoreOutcome(error: unknown, demo = false): "gone" | "unreachable" | "drop" {
  if (demo) return "drop";
  return error instanceof ApiError && error.status === 404 ? "gone" : "unreachable";
}

export function reopenLabel(failed: boolean): string {
  return failed ? "Try again" : "Reopen your last job";
}

/** A new job (the demo or an upload) overwrites the stored id, so it waits until a stored job is dealt with. */
export function canStartNew(saved: SavedJob | null): boolean {
  return saved === null;
}
