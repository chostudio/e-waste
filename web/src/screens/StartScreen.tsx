export function StartScreen({
  onStart,
  busy,
  problem,
}: {
  onStart: () => void;
  busy: boolean;
  problem: string | null;
}) {
  return (
    <main className="page start">
      <h1>Give a dead gadget a second life</h1>
      <p className="lead">
        Film a broken device. The app works out what it is, how to take it apart safely, and what you can build from its
        parts, then walks you through every step in 3D.
      </p>
      <section className="card">
        <h2>Try the demo drive</h2>
        <p>
          See the whole path with a dead 3.5-inch hard drive that becomes a wall clock. No recording needed: the demo
          replays a recorded job.
        </p>
        <button className="primary big" onClick={onStart} disabled={busy}>
          {busy ? "Starting..." : "Try the demo drive"}
        </button>
        {problem && <p className="problem">{problem}</p>}
      </section>
      <p className="fine">Recording your own device comes in a later version.</p>
    </main>
  );
}
