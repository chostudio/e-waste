// Which Detector candidates the product-confirm screen shows (web-client requirement 4): one candidate when the
// computed confidence is at least 0.8, the top 3 below that, and below 0.5 also a request for a label photo or
// a typed model number.
import type { DetectionResult } from "./contracts";

export const ONE_CANDIDATE_AT = 0.8;
export const LABEL_HELP_BELOW = 0.5;

export type Candidate = DetectionResult["candidates"][number];

export function candidatesToShow(
  candidates: readonly Candidate[],
  confidence: number | undefined,
  verifiedIndex: number | undefined,
): { index: number; candidate: Candidate }[] {
  const all = candidates.map((candidate, index) => ({ index, candidate }));
  if ((confidence ?? 0) >= ONE_CANDIDATE_AT) {
    const chosen = all[verifiedIndex ?? 0] ?? all[0];
    return chosen ? [chosen] : [];
  }
  return all.slice(0, 3);
}

export function needsLabelHelp(confidence: number | undefined): boolean {
  return (confidence ?? 0) < LABEL_HELP_BELOW;
}
