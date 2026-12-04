// Which Detector candidates the product-confirm screen shows (web-client requirement 4): one candidate when the
// computed confidence is at least 0.8, the top 3 below that, and below 0.5 also a request for a label photo or
// a typed model number.
import type { DetectionResult } from "./contracts";
import type { TemplateMatch } from "./status";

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

/** The confidence as a word, on the same bounds the screen already uses: one candidate at "high", a label request at "low". */
export function confidenceWord(confidence: number | undefined): "high" | "medium" | "low" {
  const value = confidence ?? 0;
  if (value >= ONE_CANDIDATE_AT) return "high";
  return value >= LABEL_HELP_BELOW ? "medium" : "low";
}

/**
 * The /confirm body for a live job (backend/jobs/views.py, _confirm): a unique match needs only the candidate;
 * a tie or no match needs the template the user picked, or "none". Null while that pick is missing.
 */
export function liveConfirmBody(
  match: TemplateMatch | undefined,
  candidateIndex: number,
  picked: string | null,
): Record<string, unknown> | null {
  if (!match) return null;
  if (match.match === "unique") return { candidate_index: candidateIndex };
  return picked ? { candidate_index: candidateIndex, template_category: picked } : null;
}
