// The typed model number at the product-confirm pause (spec: .kiro/specs/identify-by-label/, requirements 3, 5).
// The server checks the text again; this only keeps a request that would be refused from being sent.
import type { RecordedInput } from "./status";

export const MODEL_TEXT_MIN = 3;
export const MODEL_TEXT_MAX = 80;
export const MODEL_PLACEHOLDER = "WD Caviar AC28400";
export const MODEL_HINT = "Usually on the sticker on top or side of the device, after \u201CModel\u201D, \u201CMDL\u201D or \u201CP/N\u201D.";

// A control or line-separator character, which the server's isprintable() refuses.
const NOT_PRINTABLE = /[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/u;

/** Why this text cannot be sent, or null when it can. */
export function modelTextProblem(text: string): string | null {
  const clean = text.trim();
  if (clean.length < MODEL_TEXT_MIN) return `Type at least ${MODEL_TEXT_MIN} characters.`;
  if (clean.length > MODEL_TEXT_MAX) return `Use at most ${MODEL_TEXT_MAX} characters.`;
  if (NOT_PRINTABLE.test(clean) || !/[\p{L}\p{N}]/u.test(clean)) return "Type the model as printed, with letters or digits.";
  return null;
}

/** The pause input `POST /identify` takes; it goes through the same send as the recorded inputs. */
export function identifyInput(text: string): RecordedInput {
  return { endpoint: "/identify", body: { model_text: text.trim() } };
}
