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

/** Reopening the stored job: "gone" when the server says it does not exist, otherwise it may be a network blip. */
export function restoreOutcome(error: unknown): "gone" | "unreachable" {
  return error instanceof ApiError && error.status === 404 ? "gone" : "unreachable";
}

export function reopenLabel(failed: boolean): string {
  return failed ? "Try again" : "Reopen your last job";
}

/** A new job (the demo or an upload) overwrites the stored id, so it waits until a stored job is dealt with. */
export function canStartNew(saved: SavedJob | null): boolean {
  return saved === null;
}
