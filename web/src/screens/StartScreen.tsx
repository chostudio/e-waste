import { reopenLabel, type SavedJob } from "../api/saved";
import hero from "../assets/hero.jpg";

export function StartScreen({
  onStart,
  onOwn,
  busy,
  problem,
  saved,
  onReopen,
  onDiscardSaved,
}: {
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
  return (
    <main className="page start">
      <figure className="hero">
        <img src={hero} alt="A dead hard drive on a workbench, with a small screwdriver beside it" width={960} height={956} />
        {/* The picture is generated, and the app never passes a generated thing off as real. */}
        <figcaption>Illustration made with an AI image model</figcaption>
      </figure>
      <h1>Give a dead gadget a second life</h1>
      <p className="lead">
        Film a broken device. The app works out what it is, how to take it apart safely, and what you can build from its
        parts, then walks you through every step in 3D.
      </p>
      {saved && (
        <section className="card">
          <h2>Your earlier job</h2>
          <p>
            A job of yours is still stored in this tab, with its video on the server. Reopen it, or delete it and its
            video, before you start another.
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
      <section className="card">
        <h2>Try the demo drive</h2>
        <p>
          See the whole path with a dead 3.5-inch hard drive that becomes a wall clock. No recording needed: the demo
          replays a recorded job.
        </p>
        <button className="primary big" onClick={onStart} disabled={blocked}>
          {busy && !saved ? "Starting..." : "Try the demo drive"}
        </button>
        {problem && !saved && <p className="problem">{problem}</p>}
      </section>
      <section className="card">
        <h2>Film your own device</h2>
        <p>
          Record 10 to 30 seconds of a dead gadget, or choose a clip you already have. Before the camera opens, you see
          where the video goes and how long it is kept.
        </p>
        <button className="big" onClick={onOwn} disabled={blocked}>
          Film your own device
        </button>
      </section>
    </main>
  );
}
