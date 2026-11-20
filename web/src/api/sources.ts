// Source references: every fact on screen points at a source (product.md, "Grounded facts").
import type { SourceRef } from "./contracts";

export const KIND_TEXT: Record<SourceRef["kind"], string> = {
  ifixit_guide: "iFixit guide",
  manufacturer_page: "Manufacturer page",
  manufacturer_manual: "Manufacturer manual",
  fcc_link: "FCC filing",
  web: "Web page",
  template: "Team template",
  user_photo: "Your photo",
};

/** A link from artifact data, only when it is http or https (later these come from model output). */
export function safeUrl(url: string | undefined): string | null {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.href : null;
  } catch {
    return null;
  }
}

/** "S2#step1-2" -> { id: "S2", detail: "step1-2" }. */
export function parsePointer(pointer: string): { id: string; detail: string | null } {
  const [id = "", detail] = pointer.split("#", 2);
  return { id, detail: detail ?? null };
}

/** A readable name for a source: its title, else the last wordy segment of its URL, else its kind. */
export function sourceLabel(source: SourceRef): string {
  if (source.title) return source.title;
  if (source.url) {
    try {
      const segments = new URL(source.url).pathname.split("/").filter(Boolean);
      const wordy = [...segments].reverse().find((segment) => !/^\d+$/.test(segment));
      if (wordy) return decodeURIComponent(wordy.replace(/\+/g, " ")).replace(/[-_]+/g, " ");
    } catch {
      // not a URL: fall through
    }
  }
  if (source.ref) return source.ref;
  return KIND_TEXT[source.kind];
}

/** Find a source by pointer in one or more source lists (first match wins). */
export function findSource(pointer: string | undefined, ...lists: (readonly SourceRef[] | undefined)[]): SourceRef | null {
  if (!pointer) return null;
  const { id } = parsePointer(pointer);
  for (const list of lists) {
    const found = list?.find((source) => source.id === id);
    if (found) return found;
  }
  return null;
}
