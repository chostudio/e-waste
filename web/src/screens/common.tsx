// Pieces several screens share: the screen header with its trail, the stage list, source lists, the inventory
// card, the demo note, the delete button.
import type { ReactNode } from "react";
import type { SourceRef, UserInventory } from "../api/contracts";
import { deleteOffer } from "../api/deletion";
import type { Screen } from "../api/polling";
import { KIND_TEXT, safeUrl, sourceLabel } from "../api/sources";
import { STAGE_LABELS, type StageStatus, type StatusDocument } from "../api/status";
import { TRAIL, type TrailStep } from "./trail";

/** Marks a screen of the demo job: what it shows was recorded, and no model is answering now. */
export function RecordedBadge() {
  return (
    <span className="badge" title="A recorded run, not a live model answer">
      Recorded demo
    </span>
  );
}

function Trail({ at }: { at: TrailStep }) {
  return (
    <ol className="trail" aria-label="Where you are">
      {TRAIL.map((label, index) => (
        <li
          key={label}
          className={index < at ? "trail-done" : index === at ? "trail-now" : undefined}
          aria-current={index === at ? "step" : undefined}
        >
          <span className="trail-number">{index + 1}</span> {label}
        </li>
      ))}
    </ol>
  );
}

/** The top of every screen: the trail on a job's screens, a short label, the title and one lead sentence. */
export function ScreenHeader({
  title,
  lead,
  at,
  eyebrow,
  recorded,
  live,
}: {
  title: string;
  lead?: ReactNode;
  /** The trail step, on a job's screens. */
  at?: TrailStep | null;
  eyebrow?: string;
  /** The demo job: show the "Recorded demo" badge. */
  recorded?: boolean;
  /** The lead changes while the screen is open, so screen readers announce it. */
  live?: boolean;
}) {
  return (
    <header className="screen-head">
      {at !== undefined && at !== null && <Trail at={at} />}
      {(eyebrow || recorded) && (
        <p className="screen-meta">
          {eyebrow && <span className="eyebrow">{eyebrow}</span>}
          {recorded && <RecordedBadge />}
        </p>
      )}
      <h1>{title}</h1>
      {lead && (
        <p className="lead" aria-live={live ? "polite" : undefined}>
          {lead}
        </p>
      )}
    </header>
  );
}

const STAGE_STATUS_TEXT: Record<StageStatus["status"], string> = {
  pending: "Waiting",
  running: "Running",
  done: "Done",
  failed: "Failed",
};

export function StageList({
  stages,
  results,
}: {
  stages: StageStatus[];
  /** What each stage found (screens/stageResult.ts), shown under a done stage in place of "Done". */
  results?: Readonly<Record<string, string>>;
}) {
  const anyStandin = stages.some((stage) => stage.standin);
  return (
    <div>
      <ol className="stages">
        {stages.map((stage) => {
          const result = stage.status === "done" ? results?.[stage.name] : undefined;
          return (
            <li key={stage.name} className={`stage stage-${stage.status}`}>
              <span className="stage-dot" aria-hidden="true" />
              <span className="stage-name">{STAGE_LABELS[stage.name] ?? stage.name}</span>
              {stage.standin && (
                <span className="badge" title="Recorded example, not a model answer">
                  Recorded example
                </span>
              )}
              {result ? (
                <span className="stage-result">{result}</span>
              ) : (
                <span className="stage-status">{STAGE_STATUS_TEXT[stage.status] ?? stage.status}</span>
              )}
            </li>
          );
        })}
      </ol>
      {anyStandin && (
        <p className="fine stage-key">
          <span className="badge">Recorded example</span> This stage is not built yet. It stored a hand-written
          example that ships with the app, so its output is not a model's answer.
        </p>
      )}
    </div>
  );
}

export function StagesDisclosure({ stages }: { stages: StageStatus[] }) {
  return (
    <details className="card disclosure">
      <summary>How the agents got here</summary>
      <StageList stages={stages} />
    </details>
  );
}

export function SourceItem({ source }: { source: SourceRef }) {
  const label = sourceLabel(source);
  const href = safeUrl(source.url);
  const credit = [
    source.authors?.length ? `by ${source.authors.join(", ")}` : null,
    source.license ? `licensed ${source.license}` : null,
    source.community ? "community-written" : null,
  ]
    .filter(Boolean)
    .join(", ");
  return (
    <li className="source">
      <span className="source-id">{source.id}</span>
      <span className="source-body">
        <span className="source-kind">{KIND_TEXT[source.kind]}</span>{" "}
        {href ? (
          <a href={href} target="_blank" rel="noopener noreferrer">
            {label}
          </a>
        ) : (
          <span>{label}</span>
        )}
        {credit && <span className="fine"> ({credit})</span>}
        {source.ref && source.kind === "template" && <span className="fine"> {source.ref}</span>}
      </span>
    </li>
  );
}

export function SourceList({ sources }: { sources: readonly SourceRef[] }) {
  if (sources.length === 0) return <p className="fine">No sources listed.</p>;
  return (
    <ul className="sources">
      {sources.map((source) => (
        <SourceItem key={source.id} source={source} />
      ))}
    </ul>
  );
}

export function InventoryView({ inventory }: { inventory: UserInventory }) {
  return (
    <div className="inventory">
      <h4>Extras you have or will buy</h4>
      {inventory.extras.length === 0 ? (
        <p className="fine">None.</p>
      ) : (
        <ul>
          {inventory.extras.map((extra) => (
            <li key={extra.id}>
              <strong>
                {extra.qty} x {extra.name}
              </strong>
              {extra.spec && <span className="fine"> {extra.spec}</span>}
            </li>
          ))}
        </ul>
      )}
      <h4>Tools you own</h4>
      <p>{inventory.tools.length ? inventory.tools.join(", ") : "None listed."}</p>
      <h4>Limits</h4>
      <p>{inventory.constraints.length ? inventory.constraints.join(", ") : "None."}</p>
    </div>
  );
}

export function DemoNote() {
  return (
    <p className="note">
      <strong>Recorded demo.</strong> This job replays a recorded run, so nothing here is a live model answer. Your
      answers are already filled in.
    </p>
  );
}

/** One-tap deletion (web-client requirement 13), on the screens that offer it. */
export function DeleteJobButton({
  job,
  screen,
  onDelete,
  busy,
  own,
}: {
  job: StatusDocument;
  screen: Screen;
  onDelete: () => void;
  busy: boolean;
  /** In a row of its own, for a screen with no actions row to put it in. */
  own?: boolean;
}) {
  const label = deleteOffer(screen, job.replay);
  if (!label) return null;
  const button = (
    <button className="danger" onClick={onDelete} disabled={busy}>
      {label}
    </button>
  );
  return own ? <div className="actions">{button}</div> : button;
}

export function Card({ title, children, className }: { title?: string; children: ReactNode; className?: string }) {
  return (
    <section className={className ? `card ${className}` : "card"}>
      {title && <h2>{title}</h2>}
      {children}
    </section>
  );
}
