// Small texts the manual derives from a StepGraph step. No React, so they are tested on their own.
import type { GraphStep } from "../api/contracts";

/** The step's tool and screw count in one short line, for the header of the manual's panel. */
export function toolLine(step: Pick<GraphStep, "tool" | "fasteners">): string {
  const tool = step.tool?.trim();
  const count = step.fasteners ?? 0;
  const screws = count > 0 ? `${count} ${count === 1 ? "screw" : "screws"}` : "";
  if (!tool) return screws ? `By hand · ${screws}` : "By hand, no tool";
  return screws ? `Tool: ${tool} · ${screws}` : `Tool: ${tool}`;
}

/** Where a part of the build comes from: out of the device, or from the user's own things. */
export type Origin = "device" | "drawer";

/**
 * A part is the user's own when the build lists it as an extra or when its id is a user-inventory id (inv_...):
 * the inventory also holds things that come with an extra, such as a clock kit's hands.
 */
export function partOrigin(id: string, extraIds: ReadonlySet<string>): Origin {
  return extraIds.has(id) || id.startsWith("inv_") ? "drawer" : "device";
}

export const ORIGIN_TEXT: Record<Origin, string> = { device: "from the drive", drawer: "from your drawer" };
