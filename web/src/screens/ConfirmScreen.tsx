// Decision 1: confirm the product (web-client requirements 4 and 15). The template pick for a tie or no match
// is deferred (docs/kiro-inputs/SLICE.md), so this screen only shows the match.
import { type FormEvent, type ReactNode, useId, useState } from "react";
import { ONE_CANDIDATE_AT, candidatesToShow, confidenceWord, liveConfirmBody, needsLabelHelp } from "../api/confirm";
import type { UserInventory, VerifiedProduct } from "../api/contracts";
import { MODEL_HINT, MODEL_PLACEHOLDER, MODEL_TEXT_MAX, identifyInput, modelTextProblem } from "../api/identify";
import { nextRecordedInput } from "../api/recorded";
import type { RecordedInput, StatusDocument, TemplateMatch } from "../api/status";
import { Card, DeleteJobButton, DemoNote, InventoryView, ScreenHeader, SourceList, StagesDisclosure } from "./common";

const FEATURE_TEXT: Record<VerifiedProduct["feature_checks"][number]["feature"], string> = {
  label_layout: "Label layout",
  connectors: "Connectors",
  logo_position: "Logo position",
  shape: "Shape",
};

const BASIS_TEXT: Record<NonNullable<VerifiedProduct["confidence_basis"]>[number], string> = {
  ocr_model_agree: "the text reader and the model read the same model number",
  lookup_validated: "a lookup confirmed an identifier",
  label_read_consistent: "the label was read the same way in more than one frame",
  user_typed: "you typed the model",
  visual_features_match: "the visual features match",
  conflicting_identifier: "an identifier conflicts",
};

// Plain words for the template match; the template's id stays in the data, not on the screen.
const MATCH_TEXT: Record<TemplateMatch["match"], string> = {
  unique: "We have a teardown plan for this kind of device.",
  tie: "This looks like more than one kind of device we have a plan for.",
  none: "We have no teardown plan for this kind of device yet.",
};

function TemplateLine({ match }: { match: TemplateMatch | undefined }) {
  if (!match) return null;
  return <p className="fine">{MATCH_TEXT[match.match]}</p>;
}

function Fact({ term, children }: { term: string; children: ReactNode }) {
  return (
    <div className="fact-row">
      <dt>{term}</dt>
      <dd>{children}</dd>
    </div>
  );
}

/** What the Researcher checked, folded: the summary line carries the verdict, the rest opens on demand. */
function ProductCard({ product }: { product: VerifiedProduct }) {
  const confidence = product.confidence;
  // A check that could not run says nothing about the device; list only the ones that did.
  const checks = product.feature_checks.filter((check) => check.result !== "unclear");
  const sources = product.sources.length;
  return (
    <details className="card disclosure">
      <summary>
        {/* One flex item: the summary is a space-between row, which would pull bare text pieces apart. */}
        <span>
          What we checked: <strong>{product.verdict}</strong>
          {confidence !== undefined && <>, {confidenceWord(confidence)} confidence</>}
          {sources > 0 && <>, {sources} {sources === 1 ? "source" : "sources"}</>}
        </span>
      </summary>
      {product.confidence_basis && product.confidence_basis.length > 0 && (
        <p className="fine">Confidence comes from: {product.confidence_basis.map((b) => BASIS_TEXT[b]).join("; ")}.</p>
      )}
      {product.product && (
        <dl className="facts">
          <Fact term="Product">
            {product.product.brand} {product.product.model}
          </Fact>
          <Fact term="Category">{product.product.category}</Fact>
          {product.product.dimensions_mm && (
            <Fact term="Size">
              {product.product.dimensions_mm.w} x {product.product.dimensions_mm.h} x {product.product.dimensions_mm.d} mm
            </Fact>
          )}
          {Object.entries(product.product.specs ?? {}).map(([key, value]) => (
            <Fact key={key} term={key.replace(/_/g, " ")}>
              {value}
            </Fact>
          ))}
        </dl>
      )}
      {product.hint && <p className="problem">{product.hint}</p>}
      {checks.length > 0 && (
        <>
          <h4>Compared with reference photos</h4>
          <ul className="checks">
            {checks.map((check) => (
              <li key={check.feature}>
                <span className={`check check-${check.result}`}>{check.result}</span>
                <span>
                  {FEATURE_TEXT[check.feature]}
                  {check.note && <span className="fine"> {check.note}</span>}
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
      <h4>Sources</h4>
      <SourceList sources={product.sources} />
    </details>
  );
}

// Identify by label, requirement 5: the user types the model when the camera could not settle it.
function TypeModelForm({
  heading,
  onSend,
  busy,
}: {
  heading: string;
  onSend: (input: RecordedInput) => void;
  busy: boolean;
}) {
  const id = useId();
  const [text, setText] = useState("");
  const problem = modelTextProblem(text);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!problem && !busy) onSend(identifyInput(text));
  };
  return (
    <form className="identify-form" onSubmit={submit}>
      <label htmlFor={id}>{heading}</label>
      <input
        id={id}
        type="text"
        value={text}
        maxLength={MODEL_TEXT_MAX}
        placeholder={MODEL_PLACEHOLDER}
        autoComplete="off"
        autoCapitalize="none"
        spellCheck={false}
        aria-describedby={`${id}-hint`}
        onChange={(event) => setText(event.target.value)}
      />
      <p id={`${id}-hint`} className="fine">
        {MODEL_HINT}
      </p>
      <button type="submit" className="primary" disabled={busy || problem !== null}>
        {busy ? "Sending..." : "Check this model"}
      </button>
    </form>
  );
}

const INVENTORY_ID = "confirm-inventory";

export function ConfirmScreen({
  job,
  onSend,
  onDelete,
  busy,
  confirming,
}: {
  job: StatusDocument;
  /** `thenConfirm`: after this send, App also sends the recorded confirmation. */
  onSend: (input: RecordedInput, thenConfirm?: boolean) => void;
  onDelete: () => void;
  busy: boolean;
  /** True while the one tap still owes its confirmation. */
  confirming: boolean;
}) {
  const detection = job.artifacts.detection_result?.payload;
  const verified = job.artifacts.verified_product?.payload;
  const next = nextRecordedInput(job);
  const recordedInventory = job.recorded_inputs?.find((entry) => entry.endpoint === "/inventory");
  const recordedConfirm = job.recorded_inputs?.find((entry) => entry.endpoint === "/confirm");
  const sentInventory = job.artifacts.user_inventory?.payload;
  const shown = detection ? candidatesToShow(detection.candidates, verified?.confidence, verified?.candidate_index) : [];
  // A live job has no recorded inputs: the confirmation is built from the candidate and the template pick.
  const [picked, setPicked] = useState<string | null>(null);
  const liveIndex = shown[0]?.index ?? 0;
  const liveMatch = job.template_matches?.find((match) => match.candidate_index === liveIndex);
  const liveBody = job.replay ? null : liveConfirmBody(liveMatch, liveIndex, picked);
  const confirmIndex = typeof recordedConfirm?.body.candidate_index === "number" ? recordedConfirm.body.candidate_index : null;

  return (
    <main className="page">
      <ScreenHeader at={0} title="Is this your device?" />
      {job.replay && <DemoNote />}

      <Card title={shown.length > 1 ? "What we think it is" : "What we found"}>
        {shown.map(({ index, candidate }) => (
          <div key={index} className={`candidate ${index === confirmIndex ? "candidate-picked" : ""}`}>
            <p className="candidate-name">
              {[candidate.brand, candidate.model].filter(Boolean).join(" ") || "Unknown brand and model"}
            </p>
            <p className="candidate-category">{candidate.category}</p>
            <TemplateLine match={job.template_matches?.find((match) => match.candidate_index === index)} />
            <details className="evidence">
              <summary>How we know: {candidate.evidence.length} clues from the video</summary>
              <ul className="plain-list">
                {candidate.evidence.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </details>
          </div>
        ))}
        {detection?.visible_condition && <p className="fine">Condition: {detection.visible_condition}</p>}
        {needsLabelHelp(verified?.confidence) ? (
          <>
            <p className="problem">We are not sure what this device is. The model number on its label would settle it.</p>
            {!job.replay && <TypeModelForm heading="Type the model from the label" onSend={onSend} busy={busy} />}
          </>
        ) : (
          !job.replay &&
          (shown.length > 1 || (verified?.confidence ?? 0) < ONE_CANDIDATE_AT) && (
            <details className="identify-more">
              <summary>None of these? Type the model</summary>
              <TypeModelForm heading="Type the model from the label" onSend={onSend} busy={busy} />
            </details>
          )
        )}
      </Card>

      {!job.replay && liveMatch && liveMatch.match !== "unique" && (
        <Card title="Which category fits?">
          <div role="radiogroup" aria-label="Category">
            {[...liveMatch.options, { category: "none", label: "None of these" }].map((option) => (
              <label key={option.category} className="fine">
                <input
                  type="radio"
                  name="template-category"
                  checked={picked === option.category}
                  onChange={() => setPicked(option.category)}
                />{" "}
                {option.label}
              </label>
            ))}
          </div>
        </Card>
      )}

      {verified && <ProductCard product={verified} />}

      <div id={INVENTORY_ID} className="anchor">
        <Card title="Your inventory (optional)">
          <p className="fine">
            Extras and tools you have let the build ideas use more than the device's own parts. Skipping this starts
            you with an empty inventory.
          </p>
          {sentInventory ? (
            <>
              <InventoryView inventory={sentInventory} />
              <p className="sent">Sent.</p>
            </>
          ) : recordedInventory ? (
            <InventoryView inventory={recordedInventory.body as unknown as UserInventory} />
          ) : (
            <p className="fine">Editing the inventory comes in a later version.</p>
          )}
        </Card>
      </div>

      <div className="actions sticky-actions">
        {/* One answer for the user. The demo's recorded path sends the inventory first; the same tap sends it,
            and App sends the confirmation once the job has taken the inventory (api/recorded.ts, confirmFollowUp). */}
        <button
          className="primary big"
          disabled={
            busy ||
            confirming ||
            (next ? next.endpoint !== "/confirm" && next.endpoint !== "/inventory" : liveBody === null)
          }
          onClick={() => {
            if (next) onSend(next, next.endpoint === "/inventory");
            else if (liveBody) onSend({ endpoint: "/confirm", body: liveBody });
          }}
        >
          {busy || confirming ? "Sending..." : "Yes, this is my device"}
        </button>
      </div>
      <StagesDisclosure stages={job.stages} />
      <DeleteJobButton job={job} screen="confirm" onDelete={onDelete} busy={busy} own />
    </main>
  );
}
