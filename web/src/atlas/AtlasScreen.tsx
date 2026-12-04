// /atlas: the frame atlas. Every frame of a real hard-drive teardown and of our own Blender scene, placed on a 3D
// map by what it looks like (image embeddings, then UMAP). Two views of it:
//   A, the teardown as a path: play the real clip, and the frame of the moment travels its path through the map;
//   B, our model against reality: play our scene, rendered from above like the real clip, and each of its frames
//      is shown beside its nearest real frame, green when that frame shows the same stage, rose when it does not.
import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import "./atlas.css";
import { AtlasScene, type Mode, type SceneState } from "./AtlasScene";
import {
  type Atlas,
  type AtlasFrame,
  atTime,
  bridgeShare,
  bridges,
  clock,
  nearestReal,
  previewUrl,
  realPath,
  SOURCE_NAMES,
  STAGE_COLOURS,
  sourcePath,
  stageColour,
  stageName,
  TEARDOWN,
  tileBackground,
} from "./model";

const SPEED: Record<Mode, number> = { a: 14, b: 2.5 }; // seconds of clip per second of play

const MODES: { id: Mode; title: string; line: string }[] = [
  {
    id: "a",
    title: "A · The teardown as a path",
    line: "Play the real clip: its frame of the moment travels from island to island, stage by stage.",
  },
  {
    id: "b",
    title: "B · Our model against reality",
    line: "Play our scene, filmed from above like the real clip: each frame meets its nearest real frame.",
  },
];

function percent(x: number | null | undefined): string {
  return x === null || x === undefined ? "–" : `${Math.round(x * 100)}%`;
}

function Chip({ atlas, stage }: { atlas: Atlas; stage: string }) {
  return (
    <span className="atlas-chip">
      <i style={{ background: stageColour(stage) }} aria-hidden="true" />
      {stageName(atlas, stage)}
    </span>
  );
}

function Picture({ atlas, k, big }: { atlas: Atlas; k: number; big?: boolean }) {
  const f = atlas.frames[k];
  return (
    <img
      key={k}
      src={previewUrl(f)}
      alt={`${SOURCE_NAMES[f.s]} at ${clock(f.t)}`}
      width={384}
      height={216}
      className={`${f.s === "r" ? "" : "ours"}${big ? " big" : ""}`}
      style={{ borderColor: stageColour(f.st), ...tileBackground(k, atlas.tile) }}
    />
  );
}

function Caption({ atlas, f }: { atlas: Atlas; f: AtlasFrame }) {
  return (
    <p className="atlas-where">
      <span>{SOURCE_NAMES[f.s]}</span>
      <span className="mono">{clock(f.t)}</span>
      <Chip atlas={atlas} stage={f.st} />
    </p>
  );
}

function Neighbours({ atlas, f, onPick }: { atlas: Atlas; f: AtlasFrame; onPick: (k: number) => void }) {
  return (
    <>
      <p className="atlas-sub">Nearest frames on the map</p>
      <ul className="atlas-near">
        {f.nb.map((j, n) => {
          const g = atlas.frames[j];
          return (
            <li key={j}>
              <button type="button" onClick={() => onPick(j)} style={{ borderColor: stageColour(g.st) }}>
                <img src={previewUrl(g)} alt="" width={96} height={54} style={tileBackground(j, atlas.tile)} />
                <span className="mono">
                  {g.s === "r" ? "real" : "ours"} {clock(g.t)} · {f.sim[n].toFixed(2)}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </>
  );
}

/** One frame: its picture, where it comes from, its hand-set stage and what its real neighbours vote. */
function FramePanel({ atlas, k, onPick }: { atlas: Atlas; k: number; onPick: (k: number) => void }) {
  const f = atlas.frames[k];
  const comparable = f.s === "r" ? f.st !== "other" : TEARDOWN.has(f.st);
  const agrees = f.vote === f.st;
  return (
    <div className="atlas-frame">
      <Picture atlas={atlas} k={k} big />
      <Caption atlas={atlas} f={f} />
      <dl className="atlas-facts">
        <dt>Its {atlas.k} nearest real frames say</dt>
        <dd>
          <Chip atlas={atlas} stage={f.vote} />
          <span className={`atlas-votes ${comparable ? (agrees ? "good" : "bad") : ""}`}>
            {f.votes} of {atlas.k}
            {comparable ? (agrees ? " · right" : " · wrong") : ""}
          </span>
        </dd>
      </dl>
      <Neighbours atlas={atlas} f={f} onPick={onPick} />
    </div>
  );
}

/** One of our frames beside its nearest real frame. */
function ComparePanel({ atlas, k, onPick }: { atlas: Atlas; k: number; onPick: (k: number) => void }) {
  const f = atlas.frames[k];
  const r = nearestReal(atlas.frames, k);
  const real = r === undefined ? null : atlas.frames[r];
  const comparable = TEARDOWN.has(f.st);
  const same = real !== null && real.st === f.st;
  return (
    <div className="atlas-frame atlas-compare">
      <Picture atlas={atlas} k={k} big />
      <Caption atlas={atlas} f={f} />
      <p className={`atlas-verdict ${comparable ? (same ? "good" : "bad") : ""}`}>
        {real === null
          ? "No labelled real frame among its nearest neighbours"
          : !comparable
            ? "The real clip has no clock build: nothing to match"
            : same
              ? "Nearest real frame shows the same stage"
              : "Nearest real frame shows another stage"}
        {real !== null && <span className="mono"> · cosine {f.sim[f.nb.indexOf(r as number)].toFixed(2)}</span>}
      </p>
      {real !== null && (
        <button type="button" className="atlas-pair" onClick={() => onPick(r as number)}>
          <Picture atlas={atlas} k={r as number} big />
          <Caption atlas={atlas} f={real} />
        </button>
      )}
    </div>
  );
}

export function AtlasScreen() {
  const [atlas, setAtlas] = useState<Atlas | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<Mode>("a");
  const [selected, setSelected] = useState<number | null>(null);
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [showFilm, setShowFilm] = useState(false);
  const [showPath, setShowPath] = useState(true);
  const [showLinks, setShowLinks] = useState(true);
  const [thumbs, setThumbs] = useState(true);
  const [focus, setFocus] = useState<string | null>(null);

  useEffect(() => {
    document.title = "Frame atlas · e-waste";
    fetch("/atlas/atlas.json")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`atlas.json: HTTP ${r.status}`))))
      .then((a: Atlas) => setAtlas(a))
      .catch((e: Error) => setError(e.message));
  }, []);

  const ours = atlas?.frames.some((f) => f.s === "t") ? "t" : "f";
  const path = useMemo(() => {
    if (!atlas) return [];
    return mode === "a" ? realPath(atlas.frames) : sourcePath(atlas.frames, ours);
  }, [atlas, mode, ours]);
  const start = atlas && path.length ? atlas.frames[path[0]].t : 0;
  const end = atlas && path.length ? atlas.frames[path[path.length - 1]].t : 0;
  const step = atlas && path.length ? atTime(atlas.frames, path, t) : 0;
  const topLinks = useMemo(() => (atlas ? bridges(atlas.frames, "t") : []), [atlas]);
  const filmLinks = useMemo(() => (atlas ? bridges(atlas.frames, "f") : []), [atlas]);

  const last = useRef<number | null>(null);
  useEffect(() => {
    if (!playing) {
      last.current = null;
      return;
    }
    let raf = 0;
    const tick = (now: number) => {
      const dt = last.current === null ? 0 : (now - last.current) / 1000;
      last.current = now;
      setT((x) => {
        const next = x + dt * SPEED[mode];
        if (next >= end) {
          setPlaying(false);
          return end;
        }
        return next;
      });
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing, end, mode]);

  if (error) return <main className="atlas-page"><p className="atlas-error">The atlas did not load: {error}</p></main>;
  if (!atlas) return <main className="atlas-page"><p className="atlas-loading">Loading the atlas…</p></main>;

  // Without the top-view renders, our film is the only source of ours, so it is always on the map.
  const filmOn = showFilm || ours === "f";
  const state: SceneState = { mode, path, step, selected, playing, showFilm: filmOn, showPath, showLinks, thumbs, focus };
  const playhead = path[step] ?? null;
  const shown = selected ?? playhead;
  const onMap = new Set(atlas.frames.filter((f) => f.s !== "f" || filmOn).map((f) => f.st));
  const nReal = atlas.frames.filter((f) => f.s === "r").length;
  const nOurs = atlas.frames.filter((f) => f.s === ours).length;

  function choose(m: Mode) {
    if (m === mode) return;
    setMode(m);
    setPlaying(false);
    setSelected(null);
    setT(0);
  }

  function pick(k: number | null) {
    setPlaying(false);
    setSelected(k);
  }

  function play() {
    setSelected(null);
    if (t >= end) setT(start);
    setPlaying((p) => !p);
  }

  const comparing = shown !== null && atlas.frames[shown].s !== "r" && (mode === "b" || selected !== null);

  return (
    <main className="atlas-page">
      <header className="atlas-head">
        <p className="atlas-kicker mono">Frame atlas</p>
        <h1>One teardown, seen as a map</h1>
        <p className="atlas-lead">
          {nReal} frames of a real hard-drive teardown and {nOurs} frames of our own Blender scene, each placed by what
          it looks like. Frames that look alike sit together, so the stages of the teardown form islands, and the
          teardown itself becomes a path between them.
        </p>
      </header>

      <div className="atlas-modes" role="tablist" aria-label="View">
        {MODES.map((m) => (
          <button
            key={m.id}
            type="button"
            role="tab"
            aria-selected={mode === m.id}
            className={mode === m.id ? "on" : ""}
            onClick={() => choose(m.id)}
          >
            <strong>{m.title}</strong>
            <span>{m.line}</span>
          </button>
        ))}
      </div>
      <p className="atlas-mode-line">{MODES.find((m) => m.id === mode)?.line}</p>

      <section className="atlas-stage" aria-label="3D map of the frames">
        <div className="atlas-canvas">
          <Suspense fallback={<p className="atlas-loading">Loading pictures…</p>}>
            <AtlasScene atlas={atlas} state={state} onPick={pick} />
          </Suspense>
          <p className="atlas-hint mono">Drag to turn · scroll to zoom · tap a frame</p>
          {mode === "b" && showLinks && (
            <p className="atlas-key mono">
              <i className="good" /> same stage <i className="bad" /> another stage
            </p>
          )}
        </div>

        <aside className="atlas-panel" aria-live="polite">
          {shown !== null &&
            (comparing ? (
              <ComparePanel atlas={atlas} k={shown} onPick={pick} />
            ) : (
              <FramePanel atlas={atlas} k={shown} onPick={pick} />
            ))}
          {selected !== null && (
            <button type="button" className="atlas-clear" onClick={() => setSelected(null)}>
              Back to the timeline
            </button>
          )}
        </aside>
      </section>

      <section className="atlas-controls" aria-label="Timeline and layers">
        <div className="atlas-play">
          <button type="button" className="atlas-btn primary" onClick={play} aria-pressed={playing}>
            {playing ? "Pause" : t >= end ? "Play again" : mode === "a" ? "Play the teardown" : "Play our scene"}
          </button>
          <input
            type="range"
            min={start}
            max={end}
            step={mode === "a" ? 1 : 0.5}
            value={Math.max(start, t)}
            aria-label={mode === "a" ? "Time in the real teardown" : "Time in our scene"}
            onChange={(e) => {
              setPlaying(false);
              setSelected(null);
              setT(Number(e.target.value));
            }}
          />
          <span className="mono atlas-time">
            {clock(Math.max(start, t))} / {clock(end)}
          </span>
        </div>
        <div className="atlas-toggles">
          <label>
            <input type="checkbox" checked={showLinks} onChange={(e) => setShowLinks(e.target.checked)} /> Links to
            the nearest real frame
          </label>
          <label>
            <input type="checkbox" checked={showPath} onChange={(e) => setShowPath(e.target.checked)} /> Path in time
          </label>
          <label>
            <input type="checkbox" checked={thumbs} onChange={(e) => setThumbs(e.target.checked)} /> Pictures
          </label>
          {ours === "t" && (
            <label>
              <input type="checkbox" checked={showFilm} onChange={(e) => setShowFilm(e.target.checked)} /> Our film's
              close-ups too
            </label>
          )}
        </div>
        <ul className="atlas-legend">
          {atlas.stages.filter((s) => onMap.has(s.id)).map((s) => (
            <li key={s.id}>
              <button
                type="button"
                aria-pressed={focus === s.id}
                onClick={() => setFocus((f) => (f === s.id ? null : s.id))}
              >
                <i style={{ background: STAGE_COLOURS[s.id] }} aria-hidden="true" />
                {s.name}
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section className="atlas-scores" aria-label="How well it works">
        <div>
          <strong className="mono">{percent(atlas.scores.real_acc)}</strong>
          <span>
            of real frames are named their own stage by the vote of their {atlas.k} nearest real frames, frames within
            10 s left out. Chance would be about 20%.
          </span>
        </div>
        {topLinks.length > 0 && (
          <div>
            <strong className="mono">{percent(bridgeShare(topLinks))}</strong>
            <span>of our scene's teardown frames, seen from above, link to a real frame of the same stage.</span>
          </div>
        )}
        {filmLinks.length > 0 && (
          <div>
            <strong className="mono">{percent(bridgeShare(filmLinks))}</strong>
            <span>of our film's close-ups do the same. Same model, other camera: the angle decides much of the look.</span>
          </div>
        )}
      </section>

      <footer className="atlas-foot">
        <p>
          How it is made: each frame becomes a vector with {atlas.model}
          {atlas.variant === "centred"
            ? ", each source's average look taken out"
            : atlas.variant === "coral"
              ? ", our renders' spread matched to the real clip's (CORAL)"
              : ""}
          ; UMAP folds the vectors into three dimensions; neighbours are the closest vectors by cosine. Stage names
          were set by hand from each video's timeline, about ±10 s, and are never computed. Our frames come from our
          own Blender scene of the WD5000AAKX: once as the film cuts it, in close-ups, and once rendered again from one
          camera above the bench, the way the real clip is filmed. The real clip shows another drive. Two kinds of
          picture in our scene are AI-generated (Higgsfield): the label on the drive's lid and the two tools.
        </p>
        <p>
          Real teardown: <a href={atlas.credit.url}>“{atlas.credit.title}”</a> by {atlas.credit.author}, licensed{" "}
          {atlas.credit.licence}. Frames are cut and scaled; nothing else is changed.
        </p>
        <p>
          <a href="/">Back to the app</a>
        </p>
      </footer>
    </main>
  );
}
