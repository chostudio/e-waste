import { failureNote } from "../api/failure";
import { backLabel } from "../api/saved";
import { STATUS_LABELS, type StatusDocument } from "../api/status";
import { DeleteJobButton, StageList } from "./common";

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
      <h1>Working on your device</h1>
      <p className="lead" aria-live="polite">
        {interrupted ? "The video upload did not finish." : (STATUS_LABELS[job.status] ?? job.status)}
      </p>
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

export function FailedScreen({ job, onDelete, onRecordAgain, onLeave, busy }: { job: StatusDocument } & JobActions) {
  const note = failureNote(job.error);
  return (
    <main className="page">
      <h1>This job failed</h1>
      <section className="card problem-card">
        <h3>What went wrong</h3>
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
