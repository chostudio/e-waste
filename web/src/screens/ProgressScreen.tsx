import { useEffect, useMemo, useState } from "react";
import { failureNote } from "../api/failure";
import { backLabel } from "../api/saved";
import { STATUS_LABELS, type StatusDocument } from "../api/status";
import { DeleteJobButton, ScreenHeader, StageList } from "./common";
import { stageResults } from "./stageResult";
import { TICK_MS, tickerLead, tickerStages } from "./ticker";
import "./ticker.css";
import { trailStep } from "./trail";

export interface JobActions {
  onDelete: () => void;
  /** Delete the job, then film again. */
  onRecordAgain: () => void;
  onLeave: () => void;
  busy: boolean;
}

function RecordAgain({ onRecordAgain, busy }: { onRecordAgain: () => void; busy: boolean }) {
  return (
    <>
      <button className="primary big" onClick={onRecordAgain} disabled={busy}>
        Record again
      </button>
      <p className="fine">Record again deletes this job first.</p>
    </>
  );
}

export function ProgressScreen({ job, onDelete, onRecordAgain, busy }: { job: StatusDocument } & JobActions) {
  // After POST /uploaded the job is past `uploaded`, so the user's own job shows `uploaded` only when this tab
  // was reloaded during the upload: the file is gone, and the watchdog fails the job after 15 minutes.
  const interrupted = !job.replay && job.status === "uploaded";
  return (
    <main className="page">
      <ScreenHeader
        at={trailStep(job.status)}
        recorded={job.replay}
        title="Agents at work"
        lead={interrupted ? "The video upload did not finish." : (STATUS_LABELS[job.status] ?? job.status)}
        live
      />
      <section className="card">
        <StageList stages={job.stages} />
      </section>
      {!interrupted && <p className="fine">This page checks the job every 2 seconds.</p>}
      {interrupted ? (
        <div className="actions">
          <RecordAgain onRecordAgain={onRecordAgain} busy={busy} />
          <DeleteJobButton job={job} screen="progress" onDelete={onDelete} busy={busy} />
        </div>
      ) : (
        <DeleteJobButton job={job} screen="progress" onDelete={onDelete} busy={busy} own />
      )}
    </main>
  );
}

/**
 * The recorded demo's stages, played one by one (screens/ticker.ts): the run arrives at once, and this shows
 * the pipeline at work before the next screen. Calls `onDone` after the last stage of `queue`.
 */
export function AgentTicker({ job, queue, onDone }: { job: StatusDocument; queue: readonly string[]; onDone: () => void }) {
  const [step, setStep] = useState(0);
  useEffect(() => {
    const timer = window.setTimeout(step < queue.length ? () => setStep(step + 1) : onDone, TICK_MS);
    return () => window.clearTimeout(timer);
  }, [step, queue.length, onDone]);
  const results = useMemo(() => stageResults(job), [job]);
  return (
    <main className="page">
      <ScreenHeader
        at={trailStep(job.status)}
        recorded
        title="Agents at work"
        lead={tickerLead(queue, step, tickerStages(job.stages, queue, step))}
        live
      />
      <section className="card">
        <StageList stages={tickerStages(job.stages, queue, step)} results={results} />
      </section>
    </main>
  );
}

export function FailedScreen({ job, onDelete, onRecordAgain, onLeave, busy }: { job: StatusDocument } & JobActions) {
  const note = failureNote(job.error);
  return (
    <main className="page">
      <ScreenHeader recorded={job.replay} title="This job failed" />
      <section className="card problem-card">
        <h2>What went wrong</h2>
        {note && <p>{note}</p>}
        <p className="error-text">{job.error ?? "The server stored no error message."}</p>
      </section>
      <section className="card">
        <StageList stages={job.stages} />
      </section>
      <div className="actions">
        {!job.replay && <RecordAgain onRecordAgain={onRecordAgain} busy={busy} />}
        <DeleteJobButton job={job} screen="failed" onDelete={onDelete} busy={busy} />
        <button onClick={onLeave} disabled={busy}>
          {backLabel(job.replay)}
        </button>
      </div>
    </main>
  );
}
