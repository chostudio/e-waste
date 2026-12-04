import { Component, lazy, type ReactNode, Suspense, useEffect, useState } from "react";
import { reopenLabel, type SavedJob } from "../api/saved";
import { RecordedBadge } from "./common";
import { SamplePicker } from "../samples/SamplePicker";
import type { Sample } from "../samples/samples";
import { DEMO_REPLAYS, OWN_UNAVAILABLE } from "./start";

// three.js loads only for the live drive, after the page has painted, and only where the drive is shown.
const HeroScene = lazy(() => import("../start/HeroScene"));

/** Wide screens with a mouse get the live drive; phones and tablets keep the drawing (docs/design/first-impression). */
const HERO_MEDIA = "(min-width: 900px) and (hover: hover)";

function canShowHero(): boolean {
  if (typeof window === "undefined" || !window.matchMedia(HERO_MEDIA).matches) return false;
  try {
    const probe = document.createElement("canvas").getContext("webgl2");
    // Give the probe's context back at once: browsers cap how many a page may hold.
    probe?.getExtension("WEBGL_lose_context")?.loseContext();
    return probe !== null;
  } catch {
    return false;
  }
}

/** A failed model load or a lost canvas leaves the drawing as it was. */
class HeroBoundary extends Component<{ children: ReactNode; onFail: () => void }, { failed: boolean }> {
  override state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  override componentDidCatch() {
    this.props.onFail();
  }
  override render() {
    return this.state.failed ? null : this.props.children;
  }
}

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

interface Hero {
  /** The live drive is mounted (it may still be loading). */
  mounted: boolean;
  /** Its first frame is drawn, so it replaces the empty outline. */
  shown: boolean;
}

/**
 * The view: the empty drawing of a device nobody has filmed yet (a dashed outline, centre lines, balloons 1 to 5),
 * and over it, where the screen allows, the film's hard drive in live 3D. The drawing is the loading state and the
 * fallback: the drive fades in over it once drawn, and on any failure the drawing simply stays.
 */
function DeviceView({ hero, setHero }: { hero: Hero; setHero: (next: Hero) => void }) {
  const [still] = useState(
    () => typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  const [target, setTarget] = useState<0 | 1 | null>(still ? 1 : null);
  const [introDone, setIntroDone] = useState(still);
  const fail = () => setHero({ mounted: false, shown: false });
  const open = target !== 0;
  return (
    <figure className={hero.shown ? "drawing-view hero-shown" : "drawing-view"}>
      {hero.mounted && (
        <div
          className="hero-canvas"
          role="img"
          aria-label="A 3.5-inch hard drive in 3D, opened up: platter, head arm, magnets and board lifted apart."
        >
          <HeroBoundary onFail={fail}>
            <Suspense fallback={null}>
              <HeroScene
                target={target}
                still={still}
                onReady={() => setHero({ mounted: true, shown: true })}
                onIntroEnd={() => setIntroDone(true)}
                onLost={fail}
              />
            </Suspense>
          </HeroBoundary>
        </div>
      )}
      {hero.shown && (
        <div className="hero-controls">
          {/* aria-disabled, not disabled: the button keeps its focus and its name during the 2 s intro. */}
          <button
            type="button"
            aria-disabled={!introDone}
            onClick={() => {
              if (introDone) setTarget(open ? 0 : 1);
            }}
          >
            {open ? "Close it up" : "Take it apart"}
          </button>
          <span className="hero-hint">Drag to turn</span>
        </div>
      )}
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
        {hero.shown ? (
          <span className="view-tag">
            <span className="view-label">Illustration:</span>{" "}
            <span className="view-value">3.5-inch hard drive, modelled by hand</span>
          </span>
        ) : (
          <span className="view-tag">
            <span className="view-label">Device:</span> <span className="view-value">not filmed yet</span>
          </span>
        )}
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
  samples = null,
  onSample = () => undefined,
}: {
  /** The sample videos from GET /api/samples; null shows today's one "Try the recorded demo" button. */
  samples?: readonly Sample[] | null;
  onSample?: (id: string) => void;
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
  const [hero, setHero] = useState<Hero>({ mounted: false, shown: false });
  // Mount the live drive once the page has painted and the browser is idle.
  useEffect(() => {
    if (!canShowHero()) return;
    const start = () => setHero((now) => (now.mounted ? now : { mounted: true, shown: false }));
    if ("requestIdleCallback" in window) {
      const id = window.requestIdleCallback(start, { timeout: 800 });
      return () => window.cancelIdleCallback(id);
    }
    const id = setTimeout(start, 200);
    return () => clearTimeout(id);
  }, []);
  const blocked = busy || saved !== null;
  // One accent-coloured action per state: while a saved job waits, its Reopen button is that action, and the
  // start actions below it, disabled until it is dealt with, are plain.
  const first = saved ? "big" : "primary big";
  if (samples) {
    // With sample videos the screen is about any dead gadget: what the app does, then the devices to pick from.
    // No device is drawn large here; each sample shows its own frame.
    return (
      <main className="page start start-samples">
        <header className="start-hero">
          <h1 className="display">what's inside your dead gadget?</h1>
          <p className="lead">
            Pick a broken device. Agents find out what it is, what inside it is dangerous, and what you can build
            from its parts, then show you every step.
          </p>
        </header>
        {saved && (
          <section className="card">
            <h2>Your earlier job</h2>
            <p>A job of yours is still stored in this tab. Reopen it, or delete it, before you start another.</p>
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
        <ol className="start-steps" aria-label="What the app does with a device">
          {WHAT_IT_DOES.map((line, index) => (
            <li key={line}>
              <span className="start-step-number">{index + 1}</span>
              {line}
            </li>
          ))}
        </ol>
        <SamplePicker samples={samples} disabled={blocked} onPick={onSample} problem={saved ? null : problem} />
        {liveUploads ? (
          <div className="start-own-device">
            <button className={first} onClick={onOwn} disabled={blocked}>
              Film your own device
            </button>
          </div>
        ) : (
          <p className="fine start-own">{OWN_UNAVAILABLE}</p>
        )}
      </main>
    );
  }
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
        <DeviceView hero={hero} setHero={setHero} />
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
            <dd>{hero.shown ? "3.5-inch hard drive" : "Your device"}</dd>
          </div>
          <div>
            <dt>Scale</dt>
            <dd>{hero.shown ? "Live 3D" : "Not to scale"}</dd>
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
