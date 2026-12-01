// Decision 1: confirm the product (web-client requirements 4 and 15). The template pick for a tie or no match
// is deferred (docs/kiro-inputs/SLICE.md), so this screen only shows the match.
import type { ReactNode } from "react";
import { candidatesToShow, needsLabelHelp } from "../api/confirm";
import type { UserInventory, VerifiedProduct } from "../api/contracts";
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
  visual_features_match: "the visual features match",
  conflicting_identifier: "an identifier conflicts",
};

const MATCH_TEXT: Record<TemplateMatch["match"], string> = {
  unique: "matches one category template",
  tie: "matches more than one category template",
  none: "matches no category template",
};

function TemplateLine({ match }: { match: TemplateMatch | undefined }) {
  if (!match) return null;
  return (
    <p className="fine">
      Category {MATCH_TEXT[match.match]}
      {match.template_category ? `: ${match.template_category}` : ""}.
    </p>
  );
}

function Fact({ term, children }: { term: string; children: ReactNode }) {
  return (
    <div className="fact-row">
      <dt>{term}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function ProductCard({ product }: { product: VerifiedProduct }) {
  const confidence = product.confidence;
  return (
    <Card title="What we checked">
      <p>
        Verdict: <strong>{product.verdict}</strong>
        {confidence !== undefined && (
          <>
            {" "}
            with <strong>{Math.round(confidence * 100)}%</strong> confidence
          </>
        )}
      </p>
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
      {product.feature_checks.length > 0 && (
        <>
          <h4>Compared with reference photos</h4>
          <ul className="checks">
            {product.feature_checks.map((check) => (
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
    </Card>
  );
}

const INVENTORY_ID = "confirm-inventory";

export function ConfirmScreen({
  job,
  onSend,
  onDelete,
  busy,
}: {
  job: StatusDocument;
  onSend: (input: RecordedInput) => void;
  onDelete: () => void;
  busy: boolean;
}) {
  const detection = job.artifacts.detection_result?.payload;
  const verified = job.artifacts.verified_product?.payload;
  const next = nextRecordedInput(job);
  const recordedInventory = job.recorded_inputs?.find((entry) => entry.endpoint === "/inventory");
  const recordedConfirm = job.recorded_inputs?.find((entry) => entry.endpoint === "/confirm");
  const sentInventory = job.artifacts.user_inventory?.payload;
  const shown = detection ? candidatesToShow(detection.candidates, verified?.confidence, verified?.candidate_index) : [];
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
            <h4>Evidence</h4>
            <ul className="plain-list">
              {candidate.evidence.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </div>
        ))}
        {detection?.visible_condition && <p className="fine">Condition: {detection.visible_condition}</p>}
        {needsLabelHelp(verified?.confidence) && (
          <p className="problem">
            We are not sure. A label photo or a typed model number would settle it; that step comes in a later
            version.
          </p>
        )}
      </Card>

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
            <>
              <InventoryView inventory={recordedInventory.body as unknown as UserInventory} />
              <button
                className="primary big"
                disabled={busy || next?.endpoint !== "/inventory"}
                onClick={() => onSend(recordedInventory)}
              >
                Send this inventory
              </button>
            </>
          ) : (
            <p className="fine">Editing the inventory comes in a later version.</p>
          )}
        </Card>
      </div>

      <div className="actions sticky-actions">
        {next?.endpoint === "/confirm" ? (
          <button className="primary big" disabled={busy} onClick={() => onSend(next)}>
            {busy ? "Sending..." : "Yes, this is my device"}
          </button>
        ) : (
          // The demo sends its recorded inventory first, and that card is two screens down: take the user there.
          <button
            className="primary big"
            disabled={next?.endpoint !== "/inventory"}
            onClick={() => document.getElementById(INVENTORY_ID)?.scrollIntoView({ behavior: "smooth", block: "start" })}
          >
            {next?.endpoint === "/inventory" ? "Next: send the inventory" : "Yes, this is my device"}
          </button>
        )}
      </div>
      <StagesDisclosure stages={job.stages} />
      <DeleteJobButton job={job} screen="confirm" onDelete={onDelete} busy={busy} own />
    </main>
  );
}
