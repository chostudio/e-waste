import { STATUS_LABELS, type StatusDocument } from "../api/status";
import { StageList } from "./common";

export function ProgressScreen({ job }: { job: StatusDocument }) {
  return (
    <main className="page">
      <h1>Working on your device</h1>
      <p className="lead" aria-live="polite">
        {STATUS_LABELS[job.status] ?? job.status}
      </p>
      <section className="card">
        <StageList stages={job.stages} />
      </section>
      <p className="fine">This page checks the job every 2 seconds.</p>
    </main>
  );
}

export function FailedScreen({
  job,
  onDelete,
  onLeave,
  busy,
}: {
  job: StatusDocument;
  onDelete: () => void;
  onLeave: () => void;
  busy: boolean;
}) {
  return (
    <main className="page">
      <h1>This job failed</h1>
      <section className="card problem-card">
        <h3>What went wrong</h3>
        <p className="error-text">{job.error ?? "The server stored no error message."}</p>
      </section>
      <section className="card">
        <StageList stages={job.stages} />
      </section>
      <div className="actions">
        <button className="danger" onClick={onDelete} disabled={busy}>
          Delete this job
        </button>
        <button onClick={onLeave} disabled={busy}>
          Back to start
        </button>
      </div>
    </main>
  );
}
