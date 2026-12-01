// A blocked job ends in the DisposalHandoff card instead of a manual (safety-policy.md, "Outcomes"). The ZIP
// field of web-client requirement 12 needs POST /api/jobs/{id}/zip, which the backend does not have yet.
import type { DisposalHandoff } from "../api/contracts";
import { backLabel } from "../api/saved";
import { safeUrl } from "../api/sources";
import type { StatusDocument } from "../api/status";
import { Card, DeleteJobButton, ScreenHeader, StagesDisclosure } from "./common";

export function DisposalCard({ handoff }: { handoff: DisposalHandoff }) {
  return (
    <>
      <Card title="Why we stopped" className="problem-card">
        <p>{handoff.reason}</p>
      </Card>
      <Card title="Do this now">
        <ol>
          {handoff.do_now.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ol>
      </Card>
      <Card title="Do not">
        <ul className="warnings">
          {handoff.do_not.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </Card>
      <Card title={handoff.zip ? `Where to take it near ${handoff.zip}` : "Where to take it"}>
        <ul className="dropoffs">
          {handoff.dropoff_options.map((option) => (
            <li key={`${option.kind}-${option.label}`}>
              <p>{option.label}</p>
              <p className="dropoff-links">
                {safeUrl(option.url) && (
                  <a href={safeUrl(option.url)!} target="_blank" rel="noopener noreferrer">
                    Open the site
                  </a>
                )}
                {option.phone && <a href={`tel:${option.phone.replace(/[^0-9+]/g, "")}`}>Call {option.phone}</a>}
              </p>
            </li>
          ))}
        </ul>
      </Card>
      {handoff.manufacturer_contact && (
        <Card title="Manufacturer">
          <p>{handoff.manufacturer_contact}</p>
        </Card>
      )}
    </>
  );
}

export function BlockedScreen({
  job,
  onLeave,
  onDelete,
  busy,
}: {
  job: StatusDocument;
  onLeave: () => void;
  onDelete: () => void;
  busy: boolean;
}) {
  const handoff = job.artifacts.disposal_handoff?.payload;
  return (
    <main className="page">
      <ScreenHeader eyebrow="Stopped for safety" recorded={job.replay} title="Do not take this one apart" />
      {handoff ? (
        <DisposalCard handoff={handoff} />
      ) : (
        <p className="problem">The safety check stopped this job, but the job has no hand-off card.</p>
      )}
      <StagesDisclosure stages={job.stages} />
      <div className="actions">
        <DeleteJobButton job={job} screen="blocked" onDelete={onDelete} busy={busy} />
        <button onClick={onLeave} disabled={busy}>
          {backLabel(job.replay)}
        </button>
      </div>
    </main>
  );
}
