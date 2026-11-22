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
