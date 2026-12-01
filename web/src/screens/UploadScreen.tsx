// The upload, from creating the job to the server starting it (web-client requirements 2 and 13).
import { uploadDeleteOffer } from "../api/deletion";
import type { UploadPhase } from "../upload/flow";
import { progressText } from "../upload/limits";
import { ScreenHeader } from "./common";

export function UploadScreen({
  phase,
  busy,
  problem,
  onRetry,
  onDiscard,
  onChooseAnother,
}: {
  phase: UploadPhase;
  busy: boolean;
  problem: string | null;
  onRetry: () => void;
  /** Stop the upload and delete its job; back to the start. */
  onDiscard: () => void;
  onChooseAnother: () => void;
}) {
  const deleteLabel = uploadDeleteOffer(phase);
  const stoppedPhase = phase.step === "stopped" ? phase : null;

  return (
    <main className="page">
      <ScreenHeader eyebrow="Your own device" title={stoppedPhase ? "The upload stopped" : "Sending your video"} />
      {problem && (
        <p className="problem" role="alert">
          {problem}
        </p>
      )}

      {phase.step === "creating" && <p className="lead">Starting a job...</p>}
      {phase.step === "uploading" && (
        <section className="card">
          <p className="lead" aria-live="polite">
            Uploading: {progressText(phase.loaded, phase.total)}
          </p>
          <progress className="upload-progress" max={phase.total || 1} value={phase.loaded} />
          <p className="fine">Keep this page open until the upload finishes.</p>
        </section>
      )}
      {phase.step === "starting" && <p className="lead">Upload finished. Starting the job...</p>}
      {stoppedPhase && (
        <section className="card problem-card">
          <p>{stoppedPhase.message}</p>
        </section>
      )}

      <div className="actions">
        {stoppedPhase?.retry && (
          <button className="primary big" onClick={onRetry} disabled={busy}>
            Try again
          </button>
        )}
        {stoppedPhase && !stoppedPhase.jobId && (
          <button className={stoppedPhase.retry ? "" : "primary big"} onClick={onChooseAnother} disabled={busy}>
            Choose another clip
          </button>
        )}
        {deleteLabel ? (
          <button className="danger" onClick={onDiscard} disabled={busy}>
            {busy ? "Deleting..." : deleteLabel}
          </button>
        ) : (
          <button onClick={onDiscard} disabled={busy}>
            {stoppedPhase ? "Back to start" : "Cancel"}
          </button>
        )}
      </div>
    </main>
  );
}
