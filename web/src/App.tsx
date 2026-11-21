import { lazy, Suspense, useState } from "react";
import { screenFor } from "./api/polling";
import { useJob } from "./api/useJob";
import { BlockedScreen } from "./screens/BlockedScreen";
import { CaptureScreen } from "./screens/CaptureScreen";
import { ConfirmScreen } from "./screens/ConfirmScreen";
import { ConsentScreen } from "./screens/ConsentScreen";
import { IdeasScreen } from "./screens/IdeasScreen";
import { FailedScreen, ProgressScreen } from "./screens/ProgressScreen";
import { StartScreen } from "./screens/StartScreen";
import { UploadScreen } from "./screens/UploadScreen";
import { useUpload } from "./upload/useUpload";

// three.js, drei and the sheet load only when the manual opens, so the first screens stay light on a phone.
const ManualScreen = lazy(() => import("./screens/ManualScreen").then((module) => ({ default: module.ManualScreen })));

/** Where the "film your own device" path is before an upload begins. */
type OwnStep = "start" | "consent" | "capture";

export default function App() {
  const { job, problem, busy, restoring, startDemo, follow, send, remove, leave } = useJob();
  const upload = useUpload(follow);
  const [own, setOwn] = useState<OwnStep>("start");

  if (restoring) return <main className="page"><p className="lead">Loading your job...</p></main>;

  if (!job) {
    if (upload.phase) {
      const discardThen = (next: OwnStep) => () =>
        void upload.discard().then((gone) => {
          if (gone) setOwn(next);
        });
      return (
        <UploadScreen
          phase={upload.phase}
          busy={upload.busy}
          problem={upload.problem}
          onRetry={upload.retry}
          onDiscard={discardThen("start")}
          onChooseAnother={discardThen("capture")}
        />
      );
    }
    if (own === "consent") return <ConsentScreen onAgree={() => setOwn("capture")} onBack={() => setOwn("start")} />;
    if (own === "capture") {
      return (
        <CaptureScreen
          onPicked={(file) => {
            setOwn("start");
            upload.start(file);
          }}
          onBack={() => setOwn("start")}
        />
      );
    }
    return <StartScreen onStart={() => void startDemo()} onOwn={() => setOwn("consent")} busy={busy} problem={problem} />;
  }

  const onSend = (input: Parameters<typeof send>[0]) => void send(input);
  const onDelete = () => void remove();
  // Every recording starts at the consent screen (web-client requirement 1).
  const onRecordAgain = () =>
    void remove().then((gone) => {
      if (gone) setOwn("consent");
    });
  const banner = problem && <p className="problem banner" role="alert">{problem}</p>;

  switch (screenFor(job.status)) {
    case "manual":
      return (
        <>
          {banner}
          <Suspense fallback={<main className="page"><p className="lead">Loading the 3D manual...</p></main>}>
            <ManualScreen job={job} onLeave={leave} onDelete={onDelete} busy={busy} />
          </Suspense>
        </>
      );
    case "confirm":
      return (
        <>
          {banner}
          <ConfirmScreen job={job} onSend={onSend} onDelete={onDelete} busy={busy} />
        </>
      );
    case "ideas":
      return (
        <>
          {banner}
          <IdeasScreen job={job} onSend={onSend} onDelete={onDelete} busy={busy} />
        </>
      );
    case "blocked":
      return (
        <>
          {banner}
          <BlockedScreen job={job} onLeave={leave} onDelete={onDelete} busy={busy} />
        </>
      );
    case "failed":
      return (
        <>
          {banner}
          <FailedScreen job={job} onDelete={onDelete} onRecordAgain={onRecordAgain} onLeave={leave} busy={busy} />
        </>
      );
    default:
      return (
        <>
          {banner}
          <ProgressScreen job={job} onDelete={onDelete} onRecordAgain={onRecordAgain} onLeave={leave} busy={busy} />
        </>
      );
  }
}
