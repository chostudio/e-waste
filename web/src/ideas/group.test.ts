import { describe, expect, it } from "vitest";
import { buildIdeas, readJson } from "../test/fixtures";
import { groupByTier, REASON_TEXT } from "./group";

const ideas = buildIdeas();

describe("ideas by tier", () => {
  it("groups the demo's ideas into tiers 0, 1 and 2", () => {
    const groups = groupByTier(ideas.ideas);
    expect(groups.map((g) => [g.tier, g.ideas.map((idea) => idea.idea_id)])).toEqual([
      [0, ["idea_1"]],
      [1, ["idea_2"]],
      [2, ["idea_3"]],
    ]);
  });

  it("orders tiers whatever the input order, keeps the Ideator's order inside a tier, and drops empty tiers", () => {
    const [one, two, three] = ideas.ideas;
    const extra = { ...two!, idea_id: "idea_9", title: "Second tier-1 idea" };
    const groups = groupByTier([three!, extra, two!]);
    expect(groups.map((g) => [g.tier, g.ideas.map((idea) => idea.idea_id)])).toEqual([
      [1, ["idea_9", "idea_2"]],
      [2, ["idea_3"]],
    ]);
    expect(groupByTier([one!])).toHaveLength(1);
    expect(groupByTier([])).toEqual([]);
  });

  it("has words for every rejection reason the schema allows, and the demo rejects two ideas", () => {
    const schema = readJson<{
      properties: { rejected: { items: { properties: { reason: { enum: string[] } } } } };
    }>("schemas/build_ideas.schema.json");
    expect(Object.keys(REASON_TEXT).sort()).toEqual([...schema.properties.rejected.items.properties.reason.enum].sort());
    expect(ideas.rejected.map((r) => r.reason)).toEqual(["unknown_part", "too_many_extras"]);
  });
});
