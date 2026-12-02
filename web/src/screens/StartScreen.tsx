import { reopenLabel, type SavedJob } from "../api/saved";
import { RecordedBadge } from "./common";
import { DEMO_REPLAYS, OWN_UNAVAILABLE } from "./start";

/** What the app does with a device, in order; each line is keyed to a balloon on the empty drawing. */
const WHAT_IT_DOES: readonly string[] = [
  "Identifies it from your video",
  "Lists its parts",
  "Checks the hazards",
  "Proposes builds from those parts",
  "Shows every step in 3D",
];

/**
 * The balloons on the empty view, a drawing 320 wide and 200 high whose outline runs from (56, 24) to (264, 160):
 * each balloon's centre, and the point inside the outline its leader line ends on.
 */
const BALLOONS: readonly { at: readonly [number, number]; to: readonly [number, number] }[] = [
  { at: [24, 40], to: [72, 48] },
  { at: [24, 144], to: [72, 136] },
  { at: [196, 186], to: [186, 148] },
  { at: [296, 144], to: [248, 136] },
  { at: [296, 40], to: [248, 48] },
];

/** The view of a device nobody has filmed yet: a dashed outline, its centre lines, and the balloons 1 to 5. */
function EmptyView() {
  return (
    <figure className="drawing-view">
      <svg viewBox="0 0 320 200" aria-hidden="true" focusable="false">
        <rect className="view-outline" x="56" y="24" width="208" height="136" />
        <path className="view-centre" d="M44 92H276M160 12V172" />
        {BALLOONS.map(({ at, to }, index) => (
          <g key={index} className="view-balloon">
            <line x1={at[0]} y1={at[1]} x2={to[0]} y2={to[1]} />
            <circle className="view-leader-end" cx={to[0]} cy={to[1]} r="2" />
            <circle className="view-ring" cx={at[0]} cy={at[1]} r="11" />
            <text x={at[0]} y={at[1]} textAnchor="middle" dominantBaseline="central">
              {index + 1}
            </text>
          </g>
        ))}
      </svg>
      <figcaption>
        <span className="view-tag">
          <span className="view-label">Device:</span> <span className="view-value">not filmed yet</span>
        </span>
      </figcaption>
    </figure>
  );
}

export function StartScreen({
  liveUploads,
  onStart,
  onOwn,
  busy,
  problem,
  saved,
  onReopen,
  onDiscardSaved,
}: {
  /** The VITE_LIVE_UPLOADS build flag (start.ts). Off: the recorded demo only, and one sentence about your own device. */
  liveUploads: boolean;
  onStart: () => void;
  /** Film your own device: the consent screen comes first. */
  onOwn: () => void;
  busy: boolean;
  problem: string | null;
  /** A job of the user's own, stored in this tab, that is not open. New jobs wait until it is dealt with. */
  saved: SavedJob | null;
  onReopen: () => void;
  onDiscardSaved: () => void;
}) {
  const blocked = busy || saved !== null;
  // One accent-coloured action per state: while a saved job waits, its Reopen button is that action, and the
  // start actions below it, disabled until it is dealt with, are plain.
  const first = saved ? "big" : "primary big";
  return (
    <main className="page start">
      <div className="drawing">
        <span className="drawing-tick drawing-tick-tl" aria-hidden="true" />
        <span className="drawing-tick drawing-tick-tr" aria-hidden="true" />
        <span className="drawing-tick drawing-tick-bl" aria-hidden="true" />
        <span className="drawing-tick drawing-tick-br" aria-hidden="true" />
        <div className="drawing-zones drawing-zones-across" aria-hidden="true">
          <span>1</span>
          <span>2</span>
          <span>3</span>
          <span>4</span>
        </div>
        <div className="drawing-zones drawing-zones-down" aria-hidden="true">
          <span>A</span>
          <span>B</span>
          <span>C</span>
        </div>
        <div className="drawing-copy">
          <header className="screen-head">
            <h1 className="display">Give a dead gadget a second life</h1>
            <p className="lead">
              Film a broken device. The app works out what it is, how to take it apart safely, and what you can
              build from its parts, then walks you through every step in 3D.
            </p>
          </header>
          {saved && (
            <section className="card">
              <h2>Your earlier job</h2>
              <p>
                A job of yours is still stored in this tab, with its video on the server. Reopen it, or delete it and
                its video, before you start another.
              </p>
              <div className="actions">
                <button className="primary big" onClick={onReopen} disabled={busy}>
                  {reopenLabel(saved.failed)}
                </button>
                <button className="danger" onClick={onDiscardSaved} disabled={busy}>
                  Delete it
                </button>
              </div>
              {problem && <p className="problem">{problem}</p>}
            </section>
          )}
          <section className="start-actions" aria-label="Ways to start">
            {liveUploads && (
              <div className="start-option">
                <button className={first} onClick={onOwn} disabled={blocked}>
                  Film your own device
                </button>
                <p className="fine">
                  Record 10 to 30 seconds of a dead gadget, or choose a clip you already have. Before the camera
                  opens, you see where the video goes and how long it is kept.
                </p>
              </div>
            )}
            <div className="start-option">
              <button className={liveUploads ? "big" : first} onClick={onStart} disabled={blocked}>
                {busy && !saved ? "Starting..." : "Try the recorded demo"}
              </button>
              {problem && !saved && <p className="problem">{problem}</p>}
              <p className="fine">
                <RecordedBadge /> {DEMO_REPLAYS}
              </p>
            </div>
            {!liveUploads && <p className="fine start-own">{OWN_UNAVAILABLE}</p>}
          </section>
        </div>
        <EmptyView />
        <section className="drawing-key" aria-labelledby="drawing-key-title">
          <h2 id="drawing-key-title">What the app does with a device</h2>
          <ol>
            {WHAT_IT_DOES.map((line, index) => (
              <li key={line}>
                <span className="balloon" aria-hidden="true">
                  {index + 1}
                </span>
                {line}
              </li>
            ))}
          </ol>
        </section>
        <dl className="title-block" aria-label="Title block">
          <div className="title-block-wide">
            <dt>Title</dt>
            <dd>Your device</dd>
          </div>
          <div>
            <dt>Scale</dt>
            <dd>Not to scale</dd>
          </div>
          <div>
            <dt>Sheet</dt>
            <dd>1 of 1</dd>
          </div>
        </dl>
      </div>
    </main>
  );
}
