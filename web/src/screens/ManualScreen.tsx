// The manual: the 3D viewer fills the screen, and the steps live in a bottom sheet with snap points that leaves
// the canvas usable (web-client requirement 9). Teardown first, then the build.
import { useEffect, useMemo, useRef, useState } from "react";
import { Sheet, type SheetRef } from "react-modal-sheet";
import type { ChosenBuild, GraphStep, ModelManifest, SourceRef } from "../api/contracts";
import { nameOf, partNames } from "../api/names";
import { findSource, parsePointer, safeUrl, sourceLabel } from "../api/sources";
import type { StatusDocument } from "../api/status";
import { arLink, arNeedsHttps, currentPlatform } from "../viewer/ar";
import { phaseOf } from "../viewer/pose";
import { ManualViewer } from "../viewer/Viewer";
import { AttributionCard } from "./AttributionCard";
import { DeleteJobButton, RecordedBadge, ScreenHeader } from "./common";
import { autoplayHoldMs, ORIGIN_TEXT, partOrigin, toolLine } from "./steps";

// Ascending, as react-modal-sheet 5 wants: closed, a peek with the step header, about half, full.
const SNAP_POINTS = [0, 200, 0.6, 1];
const PEEK_SNAP = 1;
/** The 3D view stops this far above the screen's bottom edge, a little under the top of the panel at its peek. */
const VIEWER_GAP_PX = 180;
// A 1x1 transparent GIF: AR Quick Look needs an <img> inside the link even when the model has no thumbnail.
const BLANK_IMAGE = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7";

const PHASE_TEXT = { teardown: "Take it apart", build: "Build it" } as const;

type ChosenIdea = ChosenBuild["idea"];

function StepSource({ pointer, sources }: { pointer: string | undefined; sources: readonly SourceRef[] }) {
  const source = findSource(pointer, sources);
  if (!pointer || !source) return null;
  const { detail } = parsePointer(pointer);
  const where = detail ? ` (${detail.replace(/^step/, "step ")})` : "";
  const href = safeUrl(source.url);
  return (
    <p className="fine">
      Source:{" "}
      {href ? (
        <a href={href} target="_blank" rel="noopener noreferrer">
          {sourceLabel(source)}
        </a>
      ) : (
        sourceLabel(source)
      )}
      {where}
    </p>
  );
}

/** A step's parts, each marked with where it comes from, so the drive's parts and the user's own read apart. */
function PartList({ ids, names, extraIds }: { ids: readonly string[]; names: Record<string, string>; extraIds: ReadonlySet<string> }) {
  return (
    <ul className="part-list">
      {ids.map((id) => {
        const origin = partOrigin(id, extraIds);
        return (
          <li key={id}>
            <span>{nameOf(names, id)}</span>
            <span className={`origin origin-${origin}`}>{ORIGIN_TEXT[origin]}</span>
          </li>
        );
      })}
    </ul>
  );
}

/** Before step 1: what the build takes, split by where it comes from (the drive, the user's drawer, tools). */
function WhatYouNeed({
  idea,
  names,
  extraIds,
}: {
  idea: ChosenIdea;
  names: Record<string, string>;
  extraIds: ReadonlySet<string>;
}) {
  // parts_used also names the user's own parts that the model places, so only the drive's are kept here.
  const fromDevice = idea.parts_used.filter((id) => partOrigin(id, extraIds) === "device");
  return (
    <section className="need" aria-label="What you need">
      <h3>What you need</h3>
      <div className="need-columns">
        <div>
          <p className="need-head origin-device">
            {ORIGIN_TEXT.device} · {fromDevice.length}
          </p>
          <ul>
            {fromDevice.map((id) => (
              <li key={id}>{nameOf(names, id)}</li>
            ))}
          </ul>
        </div>
        <div>
          <p className="need-head origin-drawer">
            {ORIGIN_TEXT.drawer} · {idea.extras.length}
          </p>
          <ul>
            {idea.extras.map((extra) => (
              <li key={extra.name}>
                {extra.qty} × {extra.name}
              </li>
            ))}
          </ul>
        </div>
      </div>
      {idea.tools.length > 0 && <p className="fine">Tools: {idea.tools.join(", ")}</p>}
    </section>
  );
}

function StepDetail({
  step,
  names,
  sources,
  extraIds,
}: {
  step: GraphStep | undefined;
  names: Record<string, string>;
  sources: readonly SourceRef[];
  extraIds: ReadonlySet<string>;
}) {
  if (!step) return <p className="fine">This step has no text in the manual.</p>;
  return (
    <div className="step-detail">
      <p>{step.instruction}</p>
      {step.warnings.length > 0 && (
        <ul className="warnings" aria-label="Warnings">
          {step.warnings.map((warning) => (
            <li key={warning}>{warning}</li>
          ))}
        </ul>
      )}
      <dl className="facts">
        <div className="fact-row">
          <dt>Tool</dt>
          <dd>{step.tool ?? "None"}</dd>
        </div>
        {step.fasteners !== undefined && step.fasteners > 0 && (
          <div className="fact-row">
            <dt>Screws</dt>
            <dd>{step.fasteners}</dd>
          </div>
        )}
      </dl>
      <PartList ids={step.parts} names={names} extraIds={extraIds} />
      <StepSource pointer={step.source} sources={sources} />
    </div>
  );
}

function ArButton({ manifest, files }: { manifest: ModelManifest; files: Record<string, string> }) {
  const platform = useMemo(() => currentPlatform(), []);
  const link = useMemo(
    () => arLink(platform, manifest, files, window.location.href, "Exploded model"),
    [platform, manifest, files],
  );
  if (!link) {
    if (arNeedsHttps(platform, manifest, files, window.location.href)) {
      return <p className="fine">View in AR needs this site to be opened over https.</p>;
    }
    const hasAny = Boolean(manifest.usdz_key || manifest.exploded_glb_key);
    return hasAny ? <p className="fine">View in AR opens on an iPhone, an iPad or an Android phone.</p> : null;
  }
  if (link.kind === "ios") {
    // AR Quick Look recognises the link only when its one child is an <img>, so the caption sits outside it.
    return (
      <div className="ar-ios">
        <a rel="ar" href={link.href} aria-label="View in AR">
          <img src={link.thumbnail ?? BLANK_IMAGE} alt="The exploded model" width={56} height={56} />
        </a>
        <span>View in AR: tap the picture</span>
      </div>
    );
  }
  return (
    <a href={link.href} className="ar-link">
      <span>View in AR</span>
    </a>
  );
}

const REPO = "https://github.com/chostudio/e-waste";

/** Where the finished manual leads someone who wants to see how the app is made. */
function UnderTheHood() {
  const links = [
    { href: REPO, text: "Source code" },
    { href: `${REPO}/tree/main/.kiro/specs`, text: "Kiro specs" },
    { href: `${REPO}/blob/main/docs/submission/kiro-writeup.md`, text: "How we built it with Kiro" },
  ];
  return (
    <nav className="under-hood" aria-label="Under the hood">
      <h3>Under the hood</h3>
      <ul>
        {links.map((link) => (
          <li key={link.href}>
            <a href={link.href} target="_blank" rel="noopener noreferrer">
              {link.text}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}

export function ManualScreen({
  job,
  onLeave,
  onDelete,
  busy,
}: {
  job: StatusDocument;
  onLeave: () => void;
  onDelete: () => void;
  busy: boolean;
}) {
  const manifest = job.artifacts.model_manifest?.payload;
  const graph = job.artifacts.step_graph?.payload;
  const files = useMemo(() => job.files ?? {}, [job.files]);
  const names = useMemo(() => partNames(job), [job]);
  const teardownSources = job.artifacts.parts_list?.payload.sources ?? [];
  const productSources = job.artifacts.verified_product?.payload.sources ?? [];
  const chosen = job.artifacts.chosen_build?.payload;
  const graphSteps = useMemo(() => new Map((graph?.steps ?? []).map((step) => [step.id, step])), [graph]);
  const toolTexts = useMemo(
    () => Object.fromEntries((graph?.steps ?? []).map((step) => [step.id, step.tool ?? null])),
    [graph],
  );
  const extraIds = useMemo(
    () => new Set((chosen?.idea.extras ?? []).flatMap((extra) => (extra.inventory_id ? [extra.inventory_id] : []))),
    [chosen],
  );
  const [stepIndex, setStepIndex] = useState(-1);
  // After the last step the panel shows the finished build instead of a Next that no longer goes anywhere.
  const [finished, setFinished] = useState(false);
  const [playToken, setPlayToken] = useState(0);
  const [explode, setExplode] = useState(0);
  const [missing, setMissing] = useState<string[]>([]);
  const [snap, setSnap] = useState(PEEK_SNAP);
  const sheet = useRef<SheetRef>(null);
  // How much of the 3D view the panel lies over, for the camera: a snap point over 1 is in pixels, else a share
  // of the screen; the view itself ends VIEWER_GAP_PX above the screen's bottom.
  const point = SNAP_POINTS[snap] ?? 0;
  const covered = Math.max(0, (point > 1 ? point : point * window.innerHeight) - VIEWER_GAP_PX);
  // "Play all": every step plays in turn, each held long enough to watch, until the finished build.
  const [autoplay, setAutoplay] = useState(false);
  const manifestSteps = manifest?.steps;
  useEffect(() => {
    if (!autoplay || finished || !manifestSteps) return;
    const step = manifestSteps[stepIndex];
    if (!step) return;
    const timer = window.setTimeout(() => {
      if (stepIndex >= manifestSteps.length - 1) {
        setAutoplay(false);
        setFinished(true);
      } else {
        setStepIndex(stepIndex + 1);
        setPlayToken((token) => token + 1);
      }
    }, autoplayHoldMs(step.anim?.duration_s, Boolean(toolTexts[step.id])));
    return () => window.clearTimeout(timer);
  }, [autoplay, finished, manifestSteps, stepIndex, toolTexts]);

  if (!manifest) {
    return (
      <main className="page">
        <ScreenHeader at={2} recorded={job.replay} title="The manual cannot open" />
        <p className="problem">This job has no 3D model.</p>
        <div className="actions">
          <DeleteJobButton job={job} screen="manual" onDelete={onDelete} busy={busy} />
          <button onClick={onLeave}>Back to start</button>
        </div>
      </main>
    );
  }

  const steps = manifest.steps;
  const glbUrl = files[manifest.glb_key];
  // Every tap on a step takes the manual back from "Play all".
  const play = (index: number) => {
    setAutoplay(false);
    setFinished(false);
    setStepIndex(index);
    setPlayToken((token) => token + 1);
  };
  // The panel goes down to its peek, so the model is in view while the steps play.
  const playAll = () => {
    play(0);
    setAutoplay(true);
    sheet.current?.snapTo(PEEK_SNAP);
  };
  const allMinutes = Math.max(
    1,
    Math.round(
      steps.reduce((sum, step) => sum + autoplayHoldMs(step.anim?.duration_s, Boolean(toolTexts[step.id])), 0) / 60000,
    ),
  );
  const last = stepIndex >= steps.length - 1 && steps.length > 0;
  const current = steps[stepIndex];
  const currentText = current ? graphSteps.get(current.id) : undefined;
  const nextText = steps[stepIndex + 1] ? graphSteps.get(steps[stepIndex + 1]!.id) : undefined;
  const buildName = chosen?.idea.title ?? "build";
  const title = finished
    ? `Your ${buildName.toLowerCase()} is done`
    : current
      ? (currentText?.title ?? current.id)
      : chosen
        ? `Manual: ${chosen.idea.title}`
        : "Manual";

  return (
    <div className="manual">
      <div className="viewer-area" style={{ bottom: VIEWER_GAP_PX }}>
        {glbUrl ? (
          <ManualViewer
            manifest={manifest}
            glbUrl={glbUrl}
            stepIndex={stepIndex}
            playToken={playToken}
            explode={explode}
            toolTexts={toolTexts}
            onLoaded={setMissing}
            covered={covered}
            finished={finished}
          />
        ) : (
          <p className="viewer-message">The 3D model files are not available for this job.</p>
        )}
        <div className="viewer-bar">
          {/* For the user's own job Exit keeps it: the start screen offers to reopen or delete it. */}
          <button className="quiet" onClick={onLeave}>
            Exit
          </button>
          {job.replay && <RecordedBadge />}
          <button className="quiet" onClick={() => play(-1)} disabled={stepIndex === -1}>
            Whole device
          </button>
        </div>
      </div>

      <Sheet
        ref={sheet}
        isOpen
        onClose={() => sheet.current?.snapTo(PEEK_SNAP)}
        // The opening animation sometimes ends at full height, before the sheet knows its own height; the
        // manual starts with the model in view, so it goes back to its peek.
        onOpenEnd={() => sheet.current?.snapTo(PEEK_SNAP)}
        snapPoints={SNAP_POINTS}
        initialSnap={PEEK_SNAP}
        onSnap={setSnap}
        disableDismiss
        disableScrollLocking
      >
        <Sheet.Container className="sheet">
          <Sheet.Header className="sheet-header">
            <div className="drag-handle" aria-hidden="true" />
            <div className="step-nav">
              {/* Before step 1 there is nothing to go back to: that place starts "Play all" instead. */}
              {stepIndex < 0 && !finished ? (
                <button
                  className="play-all"
                  onClick={playAll}
                  aria-label={`Play all ${steps.length} steps, about ${allMinutes} min`}
                >
                  Play all
                </button>
              ) : (
                <button onClick={() => play(stepIndex - 1)} disabled={stepIndex <= -1} aria-label="Previous step">
                  Back
                </button>
              )}
              {/* Keyed by the step, so each new title comes in with its own short slide (style.css, step-in). */}
              <div className={finished ? "step-heading step-heading-done" : "step-heading"} key={finished ? "done" : stepIndex}>
                <span className="step-count">
                  {finished
                    ? `Done: ${steps.length} of ${steps.length} steps`
                    : current
                      ? `${PHASE_TEXT[phaseOf(current.id)]}: step ${stepIndex + 1} of ${steps.length}`
                      : `${steps.length} steps`}
                </span>
                <strong>{title}</strong>
                {/* Visible with the panel down, so nobody has to pull it up to learn which tool the step takes. */}
                {currentText && !finished && <span className="step-tool">{toolLine(currentText)}</span>}
              </div>
              {finished ? (
                <button className="primary" onClick={() => play(0)} aria-label="Start the manual again at step 1">
                  Watch it again
                </button>
              ) : autoplay ? (
                <button className="primary" onClick={() => setAutoplay(false)} aria-label="Stop playing every step">
                  Pause
                </button>
              ) : last ? (
                <button className="primary" onClick={() => setFinished(true)} aria-label="Finish the manual">
                  Finish
                </button>
              ) : (
                <button
                  className="primary"
                  onClick={() => play(stepIndex + 1)}
                  aria-label={stepIndex < 0 ? "Start at step 1" : `Next step: ${nextText?.title ?? ""}`}
                >
                  {stepIndex < 0 ? "Start" : "Next"}
                </button>
              )}
            </div>
            {/* How far through the manual this step is; the count above says the same in words. */}
            <div className="step-progress" aria-hidden="true">
              <span style={{ width: `${steps.length ? ((stepIndex + 1) / steps.length) * 100 : 0}%` }} />
            </div>
          </Sheet.Header>
          <Sheet.Content className="sheet-content">
            <div className="sheet-body">
              {finished ? (
                <section className="finish" aria-label="Finished">
                  <p>
                    {chosen
                      ? `From the dead drive: ${chosen.idea.parts_used
                          .filter((id) => partOrigin(id, extraIds) === "device")
                          .map((id) => nameOf(names, id).toLowerCase())
                          .join(", ")}. From your drawer: ${chosen.idea.extras.map((extra) => extra.name).join(", ")}.`
                      : "Every step is done."}{" "}
                    Take what is left of the drive to an e-waste drop-off.
                  </p>
                  <button onClick={() => play(stepIndex)}>Play the last step again</button>
                  <UnderTheHood />
                </section>
              ) : current ? (
                <>
                  <StepDetail step={currentText} names={names} sources={teardownSources} extraIds={extraIds} />
                  <button onClick={() => play(stepIndex)}>Play this step again</button>
                </>
              ) : (
                <>
                  {chosen && <WhatYouNeed idea={chosen.idea} names={names} extraIds={extraIds} />}
                  <p>
                    Tap Start to go step by step, or Play all to watch every step in turn. Each step shows what moves;
                    parts you already dealt with turn see-through. Pull this panel up for the full list.
                  </p>
                </>
              )}

              <div className="controls">
                {/* Stop the sheet from starting a drag when the slider is moved. */}
                <label className="explode" onPointerDownCapture={(event) => event.stopPropagation()}>
                  <span>Explode</span>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.01}
                    value={explode}
                    onChange={(event) => setExplode(Number(event.target.value))}
                  />
                </label>
                <ArButton manifest={manifest} files={files} />
              </div>
              {missing.length > 0 && (
                <p className="problem">These parts are missing from the 3D model: {missing.join(", ")}.</p>
              )}

              {(["teardown", "build"] as const).map((phase) => (
                <section key={phase} className="step-list">
                  <h3>{PHASE_TEXT[phase]}</h3>
                  <ol>
                    {steps.map((step, index) =>
                      phaseOf(step.id) === phase ? (
                        <li key={step.id}>
                          <button
                            className={index === stepIndex ? "active" : undefined}
                            aria-current={index === stepIndex ? "step" : undefined}
                            onClick={() => play(index)}
                          >
                            <span className="step-number">{index + 1}</span>
                            {graphSteps.get(step.id)?.title ?? step.id}
                          </button>
                        </li>
                      ) : null,
                    )}
                  </ol>
                </section>
              ))}

              <AttributionCard
                manifest={manifest}
                teardownSources={teardownSources}
                productSources={productSources}
              />
              <p className="disclaimer">
                These steps are general guidance for a first-time maker, not a substitute for a trained repair
                technician. Read the warnings on each step, stop if something looks damaged or gets hot, and go ahead at
                your own risk. Children under 13 need an adult.
              </p>
              <DeleteJobButton job={job} screen="manual" onDelete={onDelete} busy={busy} own />
            </div>
          </Sheet.Content>
        </Sheet.Container>
      </Sheet>
    </div>
  );
}
