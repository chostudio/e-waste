import { describe, expect, it, vi } from "vitest";
import { ApiError, type CreatedJob } from "../api/client";
import type { JobStatus, StatusDocument } from "../api/status";
import {
  JOB_GONE,
  NO_SERVER,
  NO_VIDEO,
  PutError,
  retryUpload,
  startJob,
  type Stopped,
  type UploadDeps,
  type UploadPhase,
  uploadVideo,
} from "./flow";
import { PUBLISHED_MAX_BYTES } from "./limits";

const doc = (id: string, status: JobStatus, error?: string): StatusDocument => ({
  id,
  status,
  replay: false,
  created_at: "2026-11-20T00:00:00+00:00",
  updated_at: "2026-11-20T00:00:00+00:00",
  stages: [],
  artifacts: {},
  ...(error ? { error } : {}),
});

const created = (id: string, maxBytes = 1000): CreatedJob => ({
  ...doc(id, "uploaded"),
  upload: { method: "PUT", url: `https://s3.test/jobs/${id}/video?sig`, expires_in: 600, max_bytes: maxBytes },
});

/** Requests that all succeed; a test replaces the ones it needs to fail. Jobs are created as job-1, job-2... */
function fakeDeps(overrides: Partial<UploadDeps> = {}) {
  let made = 0;
  const impl: UploadDeps = {
    createJob: async () => created(`job-${++made}`),
    put: async (_url, file, onProgress) => {
      onProgress(file.size / 2, file.size);
      onProgress(file.size, file.size);
    },
    markUploaded: async (id) => doc(id, "extracting_frames"),
    getJob: async (id) => doc(id, "uploaded"),
    deleteJob: async () => undefined,
    ...overrides,
  };
  return {
    createJob: vi.fn(impl.createJob),
    put: vi.fn(impl.put),
    markUploaded: vi.fn(impl.markUploaded),
    getJob: vi.fn(impl.getJob),
    deleteJob: vi.fn(impl.deleteJob),
  };
}

const clip = (bytes = 100) => new Blob([new Uint8Array(bytes)], { type: "video/mp4" });

async function run(deps: UploadDeps, file = clip(), signal = new AbortController().signal) {
  const phases: UploadPhase[] = [];
  const end = await uploadVideo(file, deps, (phase) => phases.push(phase), signal);
  return { end, phases };
}

describe("upload: the happy path", () => {
  it("creates a job, PUTs the file to its URL with progress, then calls /uploaded", async () => {
    const deps = fakeDeps();
    const { end, phases } = await run(deps);

    expect(phases.map((phase) => phase.step)).toEqual(["creating", "uploading", "uploading", "uploading", "starting"]);
    expect(phases.filter((phase) => phase.step === "uploading")).toEqual([
      { step: "uploading", jobId: "job-1", loaded: 0, total: 100 },
      { step: "uploading", jobId: "job-1", loaded: 50, total: 100 },
      { step: "uploading", jobId: "job-1", loaded: 100, total: 100 },
    ]);
    expect(deps.put.mock.calls[0]![0]).toBe("https://s3.test/jobs/job-1/video?sig");
    expect(deps.markUploaded).toHaveBeenCalledWith("job-1");
    expect(end).toEqual({ step: "started", job: doc("job-1", "extracting_frames") });
    expect(deps.deleteJob).not.toHaveBeenCalled();
  });

  it("follows the job when /uploaded answers with it already failed (the chain ran inside the request)", async () => {
    const failed = doc("job-1", "failed", "no fixture for stage detector, key abc");
    const deps = fakeDeps({ markUploaded: vi.fn(async () => failed) });
    expect((await run(deps)).end).toEqual({ step: "started", job: failed });
  });
});

describe("upload: creating the job", () => {
  it("stops on 429 and says when to try again", async () => {
    const deps = fakeDeps({
      createJob: vi.fn(async () => {
        throw new ApiError("Request was throttled. Expected available in 3540 seconds.", 429, 3540);
      }),
    });
    const { end } = await run(deps);
    expect(end).toEqual({
      step: "stopped",
      jobId: null,
      message: "Too many new jobs from your network in the last hour. Try again in about 59 minutes.",
      retry: "upload",
    });
    expect(deps.put).not.toHaveBeenCalled();
  });

  it("says 'later' on a 429 without Retry-After, and passes on other server errors", async () => {
    const throttled = fakeDeps({ createJob: vi.fn(async () => Promise.reject(new ApiError("slow down", 429))) });
    expect(((await run(throttled)).end as Stopped).message).toBe(
      "Too many new jobs from your network in the last hour. Try again later.",
    );
    const down = fakeDeps({ createJob: vi.fn(async () => Promise.reject(new ApiError("File storage is down.", 503))) });
    expect((await run(down)).end).toEqual({ step: "stopped", jobId: null, message: "File storage is down.", retry: "upload" });
  });

  it("stops when the server cannot be reached", async () => {
    const deps = fakeDeps({ createJob: vi.fn(async () => Promise.reject(new TypeError("Failed to fetch"))) });
    expect((await run(deps)).end).toEqual({ step: "stopped", jobId: null, message: NO_SERVER, retry: "upload" });
  });
});

describe("upload: the size limit", () => {
  it("refuses a file over max_bytes before sending anything, and deletes the unused job", async () => {
    const deps = fakeDeps({ createJob: vi.fn(async () => created("job-1", 99)) });
    const { end } = await run(deps, clip(100));
    expect(end).toEqual({
      step: "stopped",
      jobId: null,
      message: "The video is 1 MB; the limit is 0 MB. Record a shorter clip.",
      retry: null,
    });
    expect(deps.put).not.toHaveBeenCalled();
    expect(deps.deleteJob).toHaveBeenCalledWith("job-1");
  });

  it("keeps the job on screen for deletion when deleting it fails", async () => {
    const deps = fakeDeps({
      createJob: vi.fn(async () => created("job-1", 99)),
      deleteJob: vi.fn(async () => Promise.reject(new ApiError("File storage is down.", 503))),
    });
    const { end } = await run(deps, clip(100));
    expect(end).toMatchObject({ step: "stopped", jobId: "job-1", retry: null });
  });

  it("refuses a file over the published limit before creating a job, so no rate limit is spent", async () => {
    const deps = fakeDeps();
    const huge = { size: PUBLISHED_MAX_BYTES + 1 } as Blob; // a real Blob this size would fill memory
    const { end, phases } = await run(deps, huge);
    expect(end).toEqual({
      step: "stopped",
      jobId: null,
      message: "The video is 301 MB; the limit is 300 MB. Record a shorter clip.",
      retry: null,
    });
    expect(phases).toEqual([]);
    expect(deps.createJob).not.toHaveBeenCalled();
  });

  it("still checks the ticket's max_bytes for a file under the published limit", async () => {
    const deps = fakeDeps({ createJob: vi.fn(async () => created("job-1", 1_000_000)) });
    const { end } = await run(deps, { size: 2_000_000 } as Blob);
    expect(end).toMatchObject({ step: "stopped", jobId: null, message: expect.stringContaining("limit is 1 MB") });
    expect(deps.createJob).toHaveBeenCalledTimes(1);
    expect(deps.deleteJob).toHaveBeenCalledWith("job-1");
  });

  it("refuses an empty file", async () => {
    const deps = fakeDeps();
    expect((await run(deps, clip(0))).end).toMatchObject({ step: "stopped", message: "The file is empty. Record the clip again." });
    expect(deps.put).not.toHaveBeenCalled();
  });
});

describe("upload: the PUT", () => {
  it("stops on an expired upload URL (S3 answers 403) and offers a fresh upload", async () => {
    const deps = fakeDeps({ put: vi.fn(async () => Promise.reject(new PutError(403))) });
    const { end } = await run(deps);
    expect(end).toEqual({
      step: "stopped",
      jobId: "job-1",
      message: "The storage refused the upload. The upload link lasts 10 minutes and may have expired.",
      retry: "upload",
    });
    expect(deps.markUploaded).not.toHaveBeenCalled();
  });

  it("stops when the PUT gets no answer, or another status", async () => {
    const lost = fakeDeps({ put: vi.fn(async () => Promise.reject(new PutError(0))) });
    expect(((await run(lost)).end as Stopped).message).toBe("The upload did not finish. Check your connection and try again.");
    const broken = fakeDeps({ put: vi.fn(async () => Promise.reject(new PutError(500))) });
    expect(((await run(broken)).end as Stopped).message).toBe("The storage answered 500 to the upload. Try again.");
  });

  it("retries with a fresh job and deletes the abandoned one first", async () => {
    let attempt = 0;
    const deps = fakeDeps({
      put: vi.fn(async () => {
        if (++attempt === 1) throw new PutError(403);
      }),
    });
    const first = (await run(deps)).end as Stopped;
    expect(first).toMatchObject({ jobId: "job-1", retry: "upload" });

    const phases: UploadPhase[] = [];
    const end = await retryUpload(clip(), first, deps, (phase) => phases.push(phase), new AbortController().signal);
    expect(deps.deleteJob).toHaveBeenCalledWith("job-1");
    expect(deps.deleteJob.mock.invocationCallOrder[0]).toBeLessThan(deps.createJob.mock.invocationCallOrder[1]!);
    expect(deps.put.mock.calls[1]![0]).toBe("https://s3.test/jobs/job-2/video?sig");
    expect(deps.markUploaded).toHaveBeenCalledWith("job-2");
    expect(end).toEqual({ step: "started", job: doc("job-2", "extracting_frames") });
  });

  it("still retries when deleting the abandoned job fails", async () => {
    const deps = fakeDeps({ deleteJob: vi.fn(async () => Promise.reject(new TypeError("Failed to fetch"))) });
    const last: Stopped = { step: "stopped", jobId: "job-0", message: "x", retry: "upload" };
    const end = await retryUpload(clip(), last, deps, () => undefined, new AbortController().signal);
    expect(end).toMatchObject({ step: "started", job: { id: "job-1" } });
  });
});

describe("upload: POST /uploaded", () => {
  const failing = (error: unknown, getJob?: UploadDeps["getJob"]) =>
    fakeDeps({ markUploaded: vi.fn(async () => Promise.reject(error)), ...(getJob ? { getJob } : {}) });

  it("on 400 (empty or too large) shows the server's reason and offers a fresh upload", async () => {
    const deps = failing(new ApiError("The uploaded video is empty. Upload it again.", 400));
    expect((await run(deps)).end).toEqual({
      step: "stopped",
      jobId: "job-1",
      message: "The uploaded video is empty. Upload it again.",
      retry: "upload",
    });
  });

  it("on 409 with no video arrived, offers a fresh upload", async () => {
    const deps = failing(new ApiError("no video has arrived at the upload URL yet", 409));
    expect((await run(deps)).end).toEqual({ step: "stopped", jobId: "job-1", message: NO_VIDEO, retry: "upload" });
    expect(deps.getJob).toHaveBeenCalledWith("job-1");
  });

  it("on 409 for a job that has moved on, follows the job as it is now", async () => {
    const failed = doc("job-1", "failed", "The video upload did not finish within 15 minutes. Record the device again.");
    const deps = failing(new ApiError("/uploaded is not accepted while the job is failed", 409), vi.fn(async () => failed));
    expect((await run(deps)).end).toEqual({ step: "started", job: failed });
  });

  it("on 503 asks again for the same job, without uploading again", async () => {
    let attempt = 0;
    const deps = fakeDeps({
      markUploaded: vi.fn(async (id: string) => {
        if (++attempt === 1) throw new ApiError("File storage is not reachable right now. Try again in a minute.", 503);
        return doc(id, "extracting_frames");
      }),
    });
    const first = (await run(deps)).end as Stopped;
    expect(first).toEqual({
      step: "stopped",
      jobId: "job-1",
      message: "File storage is not reachable right now. Try again in a minute.",
      retry: "start",
    });

    const end = await retryUpload(clip(), first, deps, () => undefined, new AbortController().signal);
    expect(end).toEqual({ step: "started", job: doc("job-1", "extracting_frames") });
    expect(deps.createJob).toHaveBeenCalledTimes(1);
    expect(deps.put).toHaveBeenCalledTimes(1);
    expect(deps.deleteJob).not.toHaveBeenCalled();
  });

  it("on a network error asks again for the same job", async () => {
    const deps = failing(new TypeError("Failed to fetch"));
    expect((await run(deps)).end).toEqual({ step: "stopped", jobId: "job-1", message: NO_SERVER, retry: "start" });
  });

  it("on 404 the job is gone: nothing to delete, and a fresh upload", async () => {
    const deps = failing(new ApiError("Not found.", 404));
    expect((await run(deps)).end).toEqual({ step: "stopped", jobId: null, message: JOB_GONE, retry: "upload" });
  });
});

describe("upload: cancelling", () => {
  // The abort wiring of the real PUT (signal to xhr.abort) is tested in put.test.ts; this one only covers the flow.
  it("ends as cancelled when the PUT is aborted, never calls /uploaded, and names the job to delete", async () => {
    const controller = new AbortController();
    const deps = fakeDeps({
      put: vi.fn(async (_url: string, _file: Blob, _progress: unknown, signal: AbortSignal) => {
        controller.abort();
        expect(signal.aborted).toBe(true);
        throw new DOMException("aborted", "AbortError");
      }),
    });
    const { end } = await run(deps, clip(), controller.signal);
    expect(end).toEqual({ step: "cancelled", jobId: "job-1" });
    expect(deps.markUploaded).not.toHaveBeenCalled();
  });

  it("names the job even when /uploaded had already started it", async () => {
    const controller = new AbortController();
    const deps = fakeDeps({
      markUploaded: vi.fn(async (id: string) => {
        controller.abort();
        return doc(id, "extracting_frames");
      }),
    });
    expect((await run(deps, clip(), controller.signal)).end).toEqual({ step: "cancelled", jobId: "job-1" });
  });

  it("names the job created while the user cancelled, and sends nothing to it", async () => {
    const controller = new AbortController();
    const deps = fakeDeps({
      createJob: vi.fn(async () => {
        controller.abort();
        return created("job-9");
      }),
    });
    expect((await run(deps, clip(), controller.signal)).end).toEqual({ step: "cancelled", jobId: "job-9" });
    expect(deps.put).not.toHaveBeenCalled();
  });

  it("does nothing for a retry that was cancelled before it began", async () => {
    const controller = new AbortController();
    controller.abort();
    const deps = fakeDeps();
    const end = await startJob("job-1", deps, () => undefined, controller.signal);
    expect(end).toEqual({ step: "cancelled", jobId: "job-1" });
    expect(deps.markUploaded).not.toHaveBeenCalled();
  });
});
