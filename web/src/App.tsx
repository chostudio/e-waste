import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { screenFor } from "./api/polling";
import { confirmFollowUp, nextRecordedInput } from "./api/recorded";
import { useJob } from "./api/useJob";
import { BlockedScreen } from "./screens/BlockedScreen";
import { CaptureScreen } from "./screens/CaptureScreen";
import { ConfirmScreen } from "./screens/ConfirmScreen";
import { ConsentScreen } from "./screens/ConsentScreen";
import { IdeasScreen } from "./screens/IdeasScreen";
import { AgentTicker, FailedScreen, ProgressScreen } from "./screens/ProgressScreen";
import { LIVE_UPLOADS, type OwnStep, ownStep } from "./screens/start";
import { useSamples } from "./samples/SamplePicker";
import { StartScreen } from "./screens/StartScreen";
import { toPlay } from "./screens/ticker";
import { UploadScreen } from "./screens/UploadScreen";
import { useUpload } from "./upload/useUpload";

// three.js, drei and the sheet load only when the manual opens, so the first screens stay light on a phone.
const loadManual = () => import("./screens/ManualScreen").then((module) => ({ default: module.ManualScreen }));
const ManualScreen = lazy(loadManual);

export default function App() {
  const {
    job,
    problem,
    busy,
    restoring,
    startDemo,
    startSample,
    follow,
    send,
    remove,
    leave,
    exit,
    saved,
    reopen,
    discardSaved,
  } = useJob();
  const samples = useSamples();
  const upload = useUpload(follow);
  const [own, setOwnStep] = useState<OwnStep>("start");
  // With VITE_LIVE_UPLOADS off the consent and capture screens are never shown (screens/start.ts).
  const setOwn = (step: OwnStep) => setOwnStep(ownStep(LIVE_UPLOADS, step));
  // The banner the user closed; a new or returning problem shows it again.
  const [dismissed, setDismissed] = useState<string | null>(null);
  useEffect(() => {
    if (!problem) setDismissed(null);
  }, [problem]);
  // The recorded demo's stages the ticker has already played, for the job they belong to (screens/ticker.ts).
  const [played, setPlayed] = useState<{ id: string | null; names: ReadonlySet<string> }>({ id: null, names: new Set() });
  const jobId = job?.id ?? null;
  // Fetch the manual's code while the stages play and the confirm screen is read (about 15 s), so the 3D manual
  // opens without a "Loading" screen. A failed fetch is retried by lazy() when the manual is shown.
  useEffect(() => {
    if (jobId) void loadManual().catch(() => undefined);
  }, [jobId]);
  const queue = job?.replay ? toPlay(job.stages, played.id === jobId ? played.names : new Set()) : [];
  const queueKey = queue.join(",");
  const finishTicker = useCallback(() => {
    if (!jobId) return;
    setPlayed((old) => ({
      id: jobId,
      names: new Set([...(old.id === jobId ? old.names : []), ...queueKey.split(",")]),
    }));
  }, [jobId, queueKey]);
  // The confirm screen's one tap sends the recorded inventory, then the confirmation. The id of the job still owed
  // its confirmation lives here, not in the screen: the stage ticker may replace the screen between the two sends.
  const [owedConfirm, setOwedConfirm] = useState<string | null>(null);
  useEffect(() => {
    if (!job || owedConfirm !== job.id || busy) return;
    const followUp = confirmFollowUp(job);
    if (followUp === "wait") return;
    setOwedConfirm(null);
    const next = nextRecordedInput(job);
    if (followUp === "send" && next) void send(next);
  }, [job, owedConfirm, busy, send]);

  if (restoring) return <main className="page wait"><p className="lead">Loading your job...</p></main>;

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
    return (
      <StartScreen
        liveUploads={LIVE_UPLOADS}
        onStart={() => void startDemo()}
        onOwn={() => setOwn("consent")}
        busy={busy}
        problem={problem}
        saved={saved}
        onReopen={() => void reopen()}
        onDiscardSaved={() => void discardSaved()}
        samples={samples}
        onSample={(id) => void startSample(id)}
      />
    );
  }

  const onSend = (input: Parameters<typeof send>[0], thenConfirm = false) => {
    if (thenConfirm) setOwedConfirm(job.id);
    void send(input);
  };
  const onDelete = () => void remove();
  // Every recording starts at the consent screen (web-client requirement 1).
  const onRecordAgain = () =>
    void remove().then((gone) => {
      if (gone) setOwn("consent");
    });
  const onLeave = () => void leave();
  const banner =
    problem && problem !== dismissed ? (
      <div className="problem banner" role="alert">
        <span>{problem}</span>
        <button className="quiet" onClick={() => setDismissed(problem)} aria-label="Dismiss this message">
          Close
        </button>
      </div>
    ) : null;

  // A job that stopped shows why at once; only a job still on its way plays its stages.
  const stopped = job.status === "failed" || job.status === "blocked";
  if (queue.length > 0 && !stopped) {
    return (
      <>
        {banner}
        <AgentTicker job={job} queue={queue} onDone={finishTicker} />
      </>
    );
  }

  switch (screenFor(job.status)) {
    case "manual":
      return (
        <>
          {/* On the manual the banner sits under the top bar, so it never covers Exit. */}
          {banner && <div className="banner-manual">{banner}</div>}
          <Suspense fallback={<main className="page wait"><p className="lead">Loading the 3D manual...</p></main>}>
            <ManualScreen job={job} onLeave={exit} onDelete={onDelete} busy={busy} />
          </Suspense>
        </>
      );
    case "confirm":
      return (
        <>
          {banner}
          <ConfirmScreen
            job={job}
            onSend={onSend}
            onDelete={onDelete}
            busy={busy}
            confirming={owedConfirm === job.id}
          />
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
          <BlockedScreen job={job} onLeave={onLeave} onDelete={onDelete} busy={busy} />
        </>
      );
    case "failed":
      return (
        <>
          {banner}
          <FailedScreen job={job} onDelete={onDelete} onRecordAgain={onRecordAgain} onLeave={onLeave} busy={busy} />
        </>
      );
    default:
      return (
        <>
          {banner}
          <ProgressScreen job={job} onDelete={onDelete} onRecordAgain={onRecordAgain} onLeave={onLeave} busy={busy} />
        </>
      );
  }
}
