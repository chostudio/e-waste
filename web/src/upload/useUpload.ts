// The upload of the user's own video, from the picked file until the server starts the job; then the job is
// handed to useJob (`onStarted`), which polls it like any other.
import { useCallback, useRef, useState } from "react";
import { ApiError, createJob, deleteJob, getJob, markUploaded } from "../api/client";
import type { StatusDocument } from "../api/status";
import { storeId } from "../api/useJob";
import { jobIdOf, retryUpload, type UploadDeps, type UploadPhase, uploadVideo } from "./flow";
import { putFile } from "./put";

const DEPS: UploadDeps = { createJob, put: putFile, markUploaded, getJob, deleteJob };

export interface UploadHandle {
  /** What the upload screen shows; null when no upload is under way or stopped. */
  phase: UploadPhase | null;
  /** A delete is in flight. */
  busy: boolean;
  /** Why the last delete failed. */
  problem: string | null;
  start: (file: Blob) => void;
  retry: () => void;
  /** Stop the upload and delete its job, if any; true when nothing is left. */
  discard: () => Promise<boolean>;
}

export function useUpload(onStarted: (job: StatusDocument) => void): UploadHandle {
  const [phase, setPhase] = useState<UploadPhase | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const current = useRef<UploadPhase | null>(null);
  const file = useRef<Blob | null>(null);
  const controller = useRef<AbortController | null>(null);
  const running = useRef<Promise<UploadPhase> | null>(null);
  const storedId = useRef<string | null>(null);

  const show = useCallback((next: UploadPhase | null) => {
    current.current = next;
    setPhase(next);
    // Remember the job in this tab as soon as it exists, so a reload can still offer to delete it.
    const id = jobIdOf(next);
    if (id !== storedId.current) {
      storedId.current = id;
      storeId(id);
    }
  }, []);

  const drive = useCallback(
    (task: (report: (phase: UploadPhase) => void, signal: AbortSignal) => Promise<UploadPhase>) => {
      const ctl = new AbortController();
      controller.current = ctl;
      setProblem(null);
      const report = (next: UploadPhase) => {
        if (!ctl.signal.aborted) show(next);
      };
      // The flow maps every request error to a phase; anything else (a malformed answer) still ends the wait.
      const promise = task(report, ctl.signal).catch(
        (): UploadPhase =>
          ctl.signal.aborted
            ? { step: "cancelled", jobId: jobIdOf(current.current) }
            : { step: "stopped", jobId: jobIdOf(current.current), message: "Something went wrong.", retry: "upload" },
      );
      running.current = promise;
      void promise.then((end) => {
        if (running.current !== promise) return;
        running.current = null;
        if (end.step === "cancelled") return; // discard() deletes what is left
        if (end.step === "started") {
          show(null);
          file.current = null;
          onStarted(end.job);
          return;
        }
        show(end);
      });
    },
    [show, onStarted],
  );

  const start = useCallback(
    (picked: Blob) => {
      file.current = picked;
      show({ step: "creating" });
      drive((report, signal) => uploadVideo(picked, DEPS, report, signal));
    },
    [drive, show],
  );

  const retry = useCallback(() => {
    const last = current.current;
    const picked = file.current;
    if (last?.step !== "stopped" || !last.retry || !picked) return;
    drive((report, signal) => retryUpload(picked, last, DEPS, report, signal));
  }, [drive]);

  const discard = useCallback(async () => {
    let id = jobIdOf(current.current);
    const flow = running.current;
    if (flow) {
      controller.current?.abort();
      const end = await flow;
      id = jobIdOf(end);
    }
    if (id) {
      setBusy(true);
      setProblem(null);
      try {
        await deleteJob(id);
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 404)) {
          setProblem(error instanceof Error ? error.message : "Could not delete the job.");
          // Stay on the upload screen with the job, so the user can try the delete again.
          const last = current.current;
          show(last?.step === "stopped" ? last : { step: "stopped", jobId: id, message: "The upload was stopped.", retry: "upload" });
          return false;
        }
      } finally {
        setBusy(false);
      }
    }
    file.current = null;
    show(null);
    return true;
  }, [show]);

  return { phase, busy, problem, start, retry, discard };
}
