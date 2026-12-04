// The start screen's sample videos: one card per dead device we have a recorded run for. A card shows a real frame
// from its clip; on hover with a mouse the clip itself plays, muted. Picking a card starts that replay.
import { useEffect, useRef, useState } from "react";
import { listSamples } from "../api/client";
import { DEPTH_TEXT, MOCK_SAMPLES, POSTER_CREDIT, parseSamples, type Sample } from "./samples";

/** The samples the server offers; null while loading, when there are none, or when the endpoint does not exist. */
export function useSamples(): Sample[] | null {
  const [samples, setSamples] = useState<Sample[] | null>(null);
  useEffect(() => {
    let live = true;
    // Development only, until the backend serves the list: `?samples=mock` shows the six cards (MOCK_SAMPLES).
    const mock = import.meta.env.DEV && new URLSearchParams(window.location.search).get("samples") === "mock";
    (mock ? Promise.resolve(MOCK_SAMPLES) : listSamples())
      .then((data) => {
        if (live) setSamples(parseSamples(data));
      })
      .catch(() => {
        // No endpoint yet, or the server is away: the start screen keeps its one demo button.
      });
    return () => {
      live = false;
    };
  }, []);
  return samples;
}

function SampleCard({ sample, disabled, onPick }: { sample: Sample; disabled: boolean; onPick: () => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  const play = () => {
    const clip = video.current;
    if (!clip || !window.matchMedia("(hover: hover)").matches) return;
    void clip.play().then(
      () => setPlaying(true),
      () => undefined,
    );
  };
  const stop = () => {
    video.current?.pause();
    setPlaying(false);
  };
  return (
    <li>
      <button
        type="button"
        className={sample.depth === "manual" ? "sample-card sample-manual" : "sample-card"}
        disabled={disabled}
        onClick={onPick}
        onMouseEnter={play}
        onMouseLeave={stop}
        onFocus={play}
        onBlur={stop}
      >
        <span className="sample-media">
          <img src={sample.poster_url} alt="" width={640} height={480} loading="lazy" decoding="async" />
          {sample.clip_url && (
            <video
              ref={video}
              className={playing ? "sample-clip sample-clip-on" : "sample-clip"}
              src={sample.clip_url}
              muted
              loop
              playsInline
              preload="none"
              aria-hidden="true"
            />
          )}
          {sample.depth === "manual" && <span className="sample-flag">Full 3D manual</span>}
        </span>
        <span className="sample-text">
          <span className="sample-device">{sample.device}</span>
          <span className="sample-title">{sample.title}</span>
          <span className="sample-depth">{DEPTH_TEXT[sample.depth]}</span>
          {POSTER_CREDIT[sample.poster_url] && (
            <span className="sample-credit">Video: {POSTER_CREDIT[sample.poster_url]}, CC BY</span>
          )}
        </span>
      </button>
    </li>
  );
}

export function SamplePicker({
  samples,
  disabled,
  onPick,
  problem = null,
}: {
  samples: readonly Sample[];
  disabled: boolean;
  onPick: (id: string) => void;
  /** Why the last start failed: shown here, by the cards the user clicked, and scrolled into view. */
  problem?: string | null;
}) {
  const alert = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    if (problem) alert.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [problem]);
  return (
    <section className="samples" id="samples" aria-labelledby="samples-title">
      <header className="samples-head">
        <h2 id="samples-title">Pick a dead gadget</h2>
        <p className="fine">
          Each one is a real video and a recorded run of the agents on it. Pick one and watch what they found.
        </p>
      </header>
      {problem && (
        <p className="problem" role="alert" ref={alert}>
          {problem}
        </p>
      )}
      <ul className="sample-grid">
        {samples.map((sample) => (
          <SampleCard key={sample.id} sample={sample} disabled={disabled} onPick={() => onPick(sample.id)} />
        ))}
      </ul>
    </section>
  );
}
