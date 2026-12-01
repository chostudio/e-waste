// Build ideas grouped by tier, and the words the screen uses for tiers and rejection reasons
// (web-client requirement 5; product.md, "Closed-world ideation").
import type { BuildIdea, RejectedIdea } from "../api/contracts";

export type Tier = BuildIdea["tier"];

export const TIER_TEXT: Record<Tier, { title: string; detail: string }> = {
  0: { title: "Parts only", detail: "Uses only parts from your device." },
  1: { title: "Plus a few cheap extras", detail: "Your device's parts plus at most three cheap extras." },
  2: { title: "Needs a tool you do not have", detail: "Possible, but you would need to get a tool first." },
};

export const REASON_TEXT: Record<RejectedIdea["reason"], string> = {
  unknown_part: "Needs a part that is not in your device or your inventory",
  forbidden_part: "Uses a part the safety check forbids",
  too_many_extras: "Needs more than three bought extras",
  weapon_or_high_voltage: "Would be a weapon or make high voltage",
  powered_by_salvaged_cell: "Would run on a salvaged battery cell",
  missing_tool: "Needs a tool you do not have",
};

export interface TierGroup {
  tier: Tier;
  title: string;
  detail: string;
  ideas: BuildIdea[];
}

/** Non-empty tiers in order 0, 1, 2; each keeps the ideas in the order the Ideator gave them. */
export function groupByTier(ideas: readonly BuildIdea[]): TierGroup[] {
  const tiers: Tier[] = [0, 1, 2];
  return tiers
    .map((tier) => ({ tier, ...TIER_TEXT[tier], ideas: ideas.filter((idea) => idea.tier === tier) }))
    .filter((group) => group.ideas.length > 0);
}
