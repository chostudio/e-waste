// Sending the user's own video (web-client requirement 2; backend/README.md, "Uploading a video"):
// POST /api/jobs, one PUT of the file to the presigned URL, then POST /uploaded. The requests come in as
// `UploadDeps`, so this runs without a browser in the tests.
import { ApiError, type CreatedJob } from "../api/client";
import type { StatusDocument } from "../api/status";
import { PUBLISHED_MAX_BYTES, sizeRefusal } from "./limits";

/** A PUT to the presigned URL that did not end in a 2xx. `status` is 0 when no answer came (network, CORS). */
export class PutError extends Error {
  readonly status: number;
  constructor(status: number) {
    super(status === 0 ? "The upload did not reach the storage." : `The storage answered ${status}.`);
    this.status = status;
  }
}

export interface UploadDeps {
  createJob(): Promise<CreatedJob>;
  put(url: string, file: Blob, onProgress: (loaded: number, total: number) => void, signal: AbortSignal): Promise<void>;
  markUploaded(id: string): Promise<StatusDocument>;
  getJob(id: string): Promise<StatusDocument>;
  deleteJob(id: string): Promise<void>;
}

/**
 * How to try again after a stop. "upload": a fresh job and a new PUT; the stopped job, if any, is deleted
 * first. "start": POST /uploaded again for the same job, whose video is already stored.
 */
export type Retry = "upload" | "start";

export type UploadPhase =
  | { step: "creating" }
  | { step: "uploading"; jobId: string; loaded: number; total: number }
  | { step: "starting"; jobId: string }
  | { step: "stopped"; jobId: string | null; message: string; retry: Retry | null }
  | { step: "started"; job: StatusDocument }
  /** The user stopped it. `jobId` is the job left behind, which the caller deletes. */
  | { step: "cancelled"; jobId: string | null };

export type Stopped = Extract<UploadPhase, { step: "stopped" }>;
type Report = (phase: UploadPhase) => void;

export const NO_SERVER = "Cannot reach the server. Check your connection and try again.";
export const NO_VIDEO = "The server has not received the video. Upload it again.";
export const JOB_GONE = "This job no longer exists. Upload the clip again.";

/** The job a phase holds, if any. */
export function jobIdOf(phase: UploadPhase | null): string | null {
  if (!phase) return null;
  switch (phase.step) {
    case "uploading":
    case "starting":
    case "stopped":
    case "cancelled":
      return phase.jobId;
    case "started":
      return phase.job.id;
    default:
      return null;
  }
}

const stopped = (jobId: string | null, message: string, retry: Retry | null): Stopped => ({
  step: "stopped",
  jobId,
  message,
  retry,
});

/** Once the user has cancelled, every end is "cancelled", naming the job left behind. */
async function unlessCancelled(signal: AbortSignal, run: () => Promise<UploadPhase>): Promise<UploadPhase> {
  const end = await run();
  return signal.aborted && end.step !== "cancelled" ? { step: "cancelled", jobId: jobIdOf(end) } : end;
}

export function createProblem(error: unknown): string {
  if (!(error instanceof ApiError)) return NO_SERVER;
  if (error.status === 429) {
    const minutes = error.retryAfter === null ? null : Math.max(1, Math.ceil(error.retryAfter / 60));
    const when = minutes === null ? "later" : `in about ${minutes} minute${minutes === 1 ? "" : "s"}`;
    return `Too many new jobs from your network in the last hour. Try again ${when}.`;
  }
  return error.message;
}

export function putProblem(error: unknown, expiresIn: number): string {
  if (!(error instanceof PutError) || error.status === 0) {
    return "The upload did not finish. Check your connection and try again.";
  }
  if (error.status === 403) {
    const minutes = Math.round(expiresIn / 60);
    return `The storage refused the upload. The upload link lasts ${minutes} minutes and may have expired.`;
  }
  return `The storage answered ${error.status} to the upload. Try again.`;
}

/** Create a job, send the file to it and start it. `abandoned` is a stopped job to delete first. */
export function uploadVideo(
  file: Blob,
  deps: UploadDeps,
  report: Report,
  signal: AbortSignal,
  abandoned: string | null = null,
): Promise<UploadPhase> {
  return unlessCancelled(signal, async () => {
    // Before any request: an oversize pick must not spend one of the few new jobs the rate limit allows.
    const early = sizeRefusal(file.size, PUBLISHED_MAX_BYTES);
    if (early) return stopped(null, early, null);
    report({ step: "creating" });
    // Best effort: an abandoned job rarely holds a video (its PUT failed, or /uploaded deleted the object). If
    // one did arrive, the sweep deletes it 24 hours after the job was created, and the watchdog ends the job.
    if (abandoned) await deps.deleteJob(abandoned).catch(() => undefined);
    let created: CreatedJob;
    try {
      created = await deps.createJob();
    } catch (error) {
      return stopped(null, createProblem(error), "upload");
    }
    const id = created.id;
    if (signal.aborted) return { step: "cancelled", jobId: id };

    const refusal = sizeRefusal(file.size, created.upload.max_bytes);
    if (refusal) {
      // Nothing was sent, so the job is of no use. If deleting fails, the screen offers it again.
      const deleted = await deps.deleteJob(id).then(
        () => true,
        () => false,
      );
      return stopped(deleted ? null : id, refusal, null);
    }

    report({ step: "uploading", jobId: id, loaded: 0, total: file.size });
    try {
      await deps.put(
        created.upload.url,
        file,
        (loaded, total) => {
          if (!signal.aborted) report({ step: "uploading", jobId: id, loaded, total });
        },
        signal,
      );
    } catch (error) {
      if (signal.aborted) return { step: "cancelled", jobId: id };
      return stopped(id, putProblem(error, created.upload.expires_in), "upload");
    }
    return startJob(id, deps, report, signal);
  });
}

/** POST /uploaded for a job whose video is stored. */
export function startJob(id: string, deps: UploadDeps, report: Report, signal: AbortSignal): Promise<UploadPhase> {
  return unlessCancelled(signal, async () => {
    if (signal.aborted) return { step: "cancelled", jobId: id };
    report({ step: "starting", jobId: id });
    try {
      return { step: "started", job: await deps.markUploaded(id) };
    } catch (error) {
      return startProblem(id, error, deps);
    }
  });
}

async function startProblem(id: string, error: unknown, deps: UploadDeps): Promise<UploadPhase> {
  if (!(error instanceof ApiError)) return stopped(id, NO_SERVER, "start");
  switch (error.status) {
    case 400:
      // Empty or over the size limit: the server deleted the object, and its text says which.
      return stopped(id, error.message, "upload");
    case 404:
      return stopped(null, JOB_GONE, "upload");
    case 409: {
      // Either no object has arrived yet, or the job has left `uploaded` (an earlier call started it, or the
      // watchdog failed it). In the second case, follow the job as it is now.
      let job: StatusDocument;
      try {
        job = await deps.getJob(id);
      } catch {
        return stopped(id, error.message, "start");
      }
      return job.status === "uploaded" ? stopped(id, NO_VIDEO, "upload") : { step: "started", job };
    }
    default:
      // 503 (storage unreachable) and other server errors: the video may well be stored, so ask again.
      return stopped(id, error.message, "start");
  }
}

/** Try again after a stop, the way the stop says. */
export function retryUpload(
  file: Blob,
  last: Stopped,
  deps: UploadDeps,
  report: Report,
  signal: AbortSignal,
): Promise<UploadPhase> {
  if (last.retry === "start" && last.jobId) return startJob(last.jobId, deps, report, signal);
  return uploadVideo(file, deps, report, signal, last.jobId);
}
