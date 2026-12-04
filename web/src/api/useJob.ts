// The job the client follows: start it, poll it every 2 seconds while it runs, post pause inputs, delete it.
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, deleteJob, getJob, postInput, startDemoJob, startSampleJob } from "./client";
import { nextPollDelay } from "./polling";
import {
  canStartNew,
  decodeStored,
  encodeStored,
  leaveAction,
  restoreOutcome,
  type SavedJob,
  type StoredJob,
} from "./saved";
import type { RecordedInput, StatusDocument } from "./status";

// The job id is the only secret, so it stays in this tab (sessionStorage), never in the URL.
const STORAGE_KEY = "e-waste.job-id";

function readStored(): StoredJob | null {
  try {
    return decodeStored(sessionStorage.getItem(STORAGE_KEY));
  } catch {
    return null;
  }
}

/** Also used by the upload, so that a reload in the middle of one can still delete its job. */
export function storeId(id: string | null, demo = false): void {
  try {
    if (id) sessionStorage.setItem(STORAGE_KEY, encodeStored({ id, demo }));
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // storage blocked: the job just does not survive a reload
  }
}

const message = (error: unknown) => (error instanceof Error ? error.message : "Something went wrong.");

export interface JobHandle {
  job: StatusDocument | null;
  /** A request problem (not the job's own error, which is job.error). */
  problem: string | null;
  busy: boolean;
  restoring: boolean;
  startDemo: () => Promise<void>;
  startSample: (sample: string) => Promise<void>;
  /** Follow a job the upload has started. */
  follow: (job: StatusDocument) => void;
  send: (input: RecordedInput) => Promise<void>;
  /** Delete the job; true when it is gone. */
  remove: () => Promise<boolean>;
  /** "Back to start": the demo job is dropped; the user's own job is deleted first. True when it is gone. */
  leave: () => Promise<boolean>;
  /** "Exit" on the manual: the demo job is dropped; the user's own job stays stored, to reopen or delete. */
  exit: () => void;
  /** A job stored in this tab that is not open (left with Exit, or not reachable when the page loaded). */
  saved: SavedJob | null;
  reopen: () => Promise<void>;
  /** Delete the saved job; true when it is gone. */
  discardSaved: () => Promise<boolean>;
}

export function useJob(): JobHandle {
  const [job, setJob] = useState<StatusDocument | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [restoring, setRestoring] = useState(() => readStored() !== null);
  const [saved, setSaved] = useState<SavedJob | null>(null);
  const [retry, setRetry] = useState(0);
  const failures = useRef(0);
  // Bumped by every action; a poll answer that started under an older value is stale and dropped.
  const generation = useRef(0);

  const forget = useCallback(() => {
    generation.current += 1;
    storeId(null);
    setJob(null);
  }, []);

  // Open the job stored in this tab. Forget it only when the server says it is gone; a network blip keeps it, and
  // the start screen then offers "Try again" and holds back new jobs, which would overwrite the stored id.
  const reopen = useCallback(async () => {
    const stored = readStored();
    if (!stored) {
      setSaved(null);
      return;
    }
    const { id, demo } = stored;
    const started = generation.current;
    setBusy(true);
    setProblem(null);
    try {
      const doc = await getJob(id);
      if (generation.current !== started) return;
      setSaved(null);
      setJob(doc);
    } catch (error) {
      if (generation.current !== started) return;
      const outcome = restoreOutcome(error, demo);
      if (outcome === "drop") {
        storeId(null);
        setSaved(null);
      } else if (outcome === "gone") {
        storeId(null);
        setSaved(null);
        setProblem("Your earlier job no longer exists.");
      } else {
        setSaved({ id, failed: true });
        setProblem("Cannot reach the server to reopen your job.");
      }
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    if (readStored()) void reopen().finally(() => setRestoring(false));
  }, [reopen]);

  useEffect(() => {
    if (!job) return;
    const delay = nextPollDelay(job.status, failures.current);
    if (delay === null) return;
    const started = generation.current;
    const timer = setTimeout(() => {
      getJob(job.id)
        .then((doc) => {
          if (generation.current !== started) return;
          failures.current = 0;
          setProblem(null);
          setJob(doc);
        })
        .catch((error: unknown) => {
          if (generation.current !== started) return;
          if (error instanceof ApiError && error.status === 404) {
            forget();
            setProblem("This job no longer exists.");
            return;
          }
          failures.current += 1;
          setProblem("Cannot reach the server. Trying again.");
          setRetry((n) => n + 1);
        });
    }, delay);
    return () => clearTimeout(timer);
  }, [job, retry, forget]);

  const run = useCallback(async (action: () => Promise<StatusDocument | null>): Promise<boolean> => {
    generation.current += 1;
    setBusy(true);
    setProblem(null);
    try {
      const doc = await action();
      failures.current = 0;
      storeId(doc?.id ?? null, doc?.replay === true);
      setJob(doc);
      return true;
    } catch (error) {
      setProblem(message(error));
      // The action dropped the poll in flight; a running job keeps being followed.
      setRetry((n) => n + 1);
      return false;
    } finally {
      setBusy(false);
    }
  }, []);

  const startDemo = useCallback(async () => {
    if (!canStartNew(saved)) return;
    await run(startDemoJob);
  }, [run, saved]);

  /** Start the recorded replay of one sample video from the start screen's cards. */
  const startSample = useCallback(
    async (sample: string) => {
      if (!canStartNew(saved)) return;
      await run(() => startSampleJob(sample));
    },
    [run, saved],
  );

  const follow = useCallback(
    (doc: StatusDocument) => {
      void run(async () => doc);
    },
    [run],
  );

  const send = useCallback(
    async (input: RecordedInput) => {
      if (!job) return;
      const id = job.id;
      await run(async () => {
        try {
          return await postInput(id, input);
        } catch (error) {
          // A 409 or 400 means the screen was behind the job: show the job as it is now, with the reason.
          if (error instanceof ApiError && (error.status === 409 || error.status === 400)) {
            const fresh = await getJob(id);
            setJob(fresh);
          }
          throw error;
        }
      });
    },
    [job, run],
  );

  const remove = useCallback(async () => {
    if (!job) return true;
    const id = job.id;
    return run(async () => {
      try {
        await deleteJob(id);
      } catch (error) {
        // Already gone is what the user asked for.
        if (!(error instanceof ApiError && error.status === 404)) throw error;
      }
      return null;
    });
  }, [job, run]);

  const finish = useCallback(
    async (keepResult: boolean): Promise<boolean> => {
      if (!job) return true;
      const action = leaveAction(job.replay, keepResult);
      if (action === "delete") return remove();
      if (action === "keep") {
        // The id is already stored; stop following the job and show the start screen with it offered.
        generation.current += 1;
        setSaved({ id: job.id, failed: false });
        setJob(null);
      } else {
        forget();
      }
      setProblem(null);
      return true;
    },
    [job, remove, forget],
  );

  const leave = useCallback(() => finish(false), [finish]);
  const exit = useCallback(() => void finish(true), [finish]);

  const discardSaved = useCallback(async () => {
    const id = saved?.id ?? readStored()?.id;
    if (!id) return true;
    setBusy(true);
    setProblem(null);
    try {
      await deleteJob(id);
    } catch (error) {
      // Already gone is what the user asked for.
      if (!(error instanceof ApiError && error.status === 404)) {
        setProblem(message(error));
        return false;
      }
    } finally {
      setBusy(false);
    }
    storeId(null);
    setSaved(null);
    return true;
  }, [saved]);

  return { job, problem, busy, restoring, startDemo, startSample, follow, send, remove, leave, exit, saved, reopen, discardSaved };
}
