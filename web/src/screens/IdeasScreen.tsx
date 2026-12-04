// Decision 2: choose a build (web-client requirements 5 and 15). Ideas come grouped by tier; rejected ideas show
// with their reason, because the closed world is the point (product.md). The confirm_photo answers and the chat
// (/ideate) are not in this slice.
import type { BuildIdea, Extra, UserInventory } from "../api/contracts";
import { nameOf, partNames } from "../api/names";
import { nextRecordedInput } from "../api/recorded";
import type { RecordedInput, StatusDocument } from "../api/status";
import { groupByTier, REASON_TEXT } from "../ideas/group";
import { partOrigin } from "./steps";
import { Card, DeleteJobButton, DemoNote, InventoryView, ScreenHeader, StagesDisclosure } from "./common";

function IdeaCard({
  idea,
  names,
  choice,
}: {
  idea: BuildIdea;
  names: Record<string, string>;
  choice: RecordedInput | null;
}) {
  const extras: readonly Extra[] = idea.extras;
  const cost = extras.reduce((sum, extra) => sum + extra.qty * extra.est_cost_usd, 0);
  const extraIds = new Set(extras.flatMap((extra) => (extra.inventory_id ? [extra.inventory_id] : [])));
  const deviceParts = idea.parts_used.filter((id) => partOrigin(id, extraIds) === "device");
  const notes = typeof choice?.body.user_notes === "string" ? choice.body.user_notes : null;
  return (
    <article className={choice ? "card idea idea-picked" : "card idea"}>
      {/* Only the demo job has a recorded choice; on a job of the user's own no idea carries this tag. */}
      {choice && (
        <p className="idea-tag">
          <span className="badge badge-accent">Recorded choice</span>
        </p>
      )}
      <h3>{idea.title}</h3>
      <p>{idea.pitch}</p>
      <dl className="facts">
        <div className="fact-row">
          {/* Only the device's own parts: the extras have their own row just below. */}
          <dt>From the device</dt>
          <dd>{deviceParts.map((id) => nameOf(names, id)).join(", ")}</dd>
        </div>
        {extras.length > 0 && (
          <div className="fact-row">
            <dt>Extras</dt>
            <dd>
              {extras.map((extra) => `${extra.qty} x ${extra.name}`).join(", ")} (about ${cost.toFixed(2)})
            </dd>
          </div>
        )}
        <div className="fact-row">
          <dt>Tools</dt>
          <dd>{idea.tools.length ? idea.tools.join(", ") : "No extra tools"}</dd>
        </div>
        <div className="fact-row">
          <dt>Effort</dt>
          <dd>
            Difficulty {idea.difficulty} of 5, about {idea.time_minutes} minutes
          </dd>
        </div>
      </dl>
      {idea.safety_notes && idea.safety_notes.length > 0 && (
        // The idea the user picks shows its warnings; the others fold them under one line.
        <details className="warnings-fold" open={Boolean(choice)}>
          <summary>
            {idea.safety_notes.length} safety {idea.safety_notes.length === 1 ? "note" : "notes"}
          </summary>
          <ul className="warnings">
            {idea.safety_notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </details>
      )}
      {/* The Build button for this idea sits in the screen's sticky bar (IdeasScreen), always in view. */}
      {notes && <p className="fine">Your note: {notes}</p>}
    </article>
  );
}

export function IdeasScreen({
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
  const ideas = job.artifacts.build_ideas?.payload;
  const inventory = job.artifacts.user_inventory?.payload;
  const names = partNames(job);
  const next = nextRecordedInput(job);
  const choice = next?.endpoint === "/choose" ? next : null;
  const chosenId = typeof choice?.body.idea_id === "string" ? choice.body.idea_id : null;
  const chosenTitle = ideas?.ideas.find((idea) => idea.idea_id === chosenId)?.title ?? null;

  return (
    <main className="page ideas">
      <ScreenHeader
        at={1}
        title="What do you want to build?"
        lead={job.replay && chosenTitle ? `The replay builds the ${chosenTitle.toLowerCase()}.` : undefined}
      />
      {job.replay && <DemoNote />}
      {!ideas && <p className="problem">The job has no build ideas.</p>}
      {next?.endpoint === "/inventory" && (
        <Card title="Your inventory">
          <InventoryView inventory={next.body as unknown as UserInventory} />
          <button className="primary big" disabled={busy} onClick={() => onSend(next)}>
            Send this inventory
          </button>
        </Card>
      )}
      <div className="tiers">
      {ideas &&
        groupByTier(ideas.ideas).map((group) => (
          <section key={group.tier} className="tier">
            <header className="tier-head">
              <p className="eyebrow">Tier {group.tier}</p>
              <h2>{group.title}</h2>
              <p className="fine">{group.detail}</p>
            </header>
            {group.ideas.map((idea) => (
              <IdeaCard
                key={idea.idea_id}
                idea={idea}
                names={names}
                choice={idea.idea_id === chosenId ? choice : null}
              />
            ))}
          </section>
        ))}
      </div>
      {choice && chosenTitle && (
        // Always in view, as on the confirm screen: the one action of this screen.
        <div className="actions sticky-actions">
          <button className="primary big" disabled={busy} onClick={() => onSend(choice)}>
            {busy ? "Sending..." : `Build this: ${chosenTitle}`}
          </button>
        </div>
      )}
      {ideas && ideas.rejected.length > 0 && (
        <details className="card disclosure rejected">
          <summary>
            {ideas.rejected.length} {ideas.rejected.length === 1 ? "idea" : "ideas"} we turned down
          </summary>
          <p className="fine">Every idea must use only your device's parts and your inventory, and pass the safety rules.</p>
          <ul>
            {ideas.rejected.map((idea) => (
              <li key={idea.title}>
                <strong>{idea.title}</strong>
                <span className="reason">{REASON_TEXT[idea.reason]}</span>
                {idea.detail && <span className="fine">{idea.detail}</span>}
              </li>
            ))}
          </ul>
        </details>
      )}
      {inventory && (
        <details className="card disclosure">
          <summary>Your inventory</summary>
          <InventoryView inventory={inventory} />
        </details>
      )}
      <StagesDisclosure stages={job.stages} />
      <DeleteJobButton job={job} screen="ideas" onDelete={onDelete} busy={busy} own />
    </main>
  );
}
