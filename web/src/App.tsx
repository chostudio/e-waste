import { lazy, Suspense } from "react";
import { screenFor } from "./api/polling";
import { useJob } from "./api/useJob";
import { BlockedScreen } from "./screens/BlockedScreen";
import { ConfirmScreen } from "./screens/ConfirmScreen";
import { IdeasScreen } from "./screens/IdeasScreen";
import { FailedScreen, ProgressScreen } from "./screens/ProgressScreen";
import { StartScreen } from "./screens/StartScreen";

// three.js, drei and the sheet load only when the manual opens, so the first screens stay light on a phone.
const ManualScreen = lazy(() => import("./screens/ManualScreen").then((module) => ({ default: module.ManualScreen })));

export default function App() {
  const { job, problem, busy, restoring, startDemo, send, remove, leave } = useJob();

  if (restoring) return <main className="page"><p className="lead">Loading your job...</p></main>;
  if (!job) return <StartScreen onStart={() => void startDemo()} busy={busy} problem={problem} />;

  const onSend = (input: Parameters<typeof send>[0]) => void send(input);
  const banner = problem && <p className="problem banner" role="alert">{problem}</p>;

  switch (screenFor(job.status)) {
    case "manual":
      return (
        <>
          {banner}
          <Suspense fallback={<main className="page"><p className="lead">Loading the 3D manual...</p></main>}>
            <ManualScreen job={job} onLeave={leave} />
          </Suspense>
        </>
      );
    case "confirm":
      return (
        <>
          {banner}
          <ConfirmScreen job={job} onSend={onSend} busy={busy} />
        </>
      );
    case "ideas":
      return (
        <>
          {banner}
          <IdeasScreen job={job} onSend={onSend} busy={busy} />
        </>
      );
    case "blocked":
      return <BlockedScreen job={job} onLeave={leave} />;
    case "failed":
      return <FailedScreen job={job} onDelete={() => void remove()} onLeave={leave} busy={busy} />;
    default:
      return (
        <>
          {banner}
          <ProgressScreen job={job} />
        </>
      );
  }
}
