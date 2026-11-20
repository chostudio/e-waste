// Tool animations. A StepGraph step names its tool only as free text, so the viewer finds the tool's scene part
// through the tool table of the modeler spec input (docs/kiro-inputs/modeler.md, "Tools"):
//   screwdriver_spin + tool text containing "torx" (any case) -> torx_screwdriver
//   spudger_pry      + any tool text                          -> spudger
// A step whose tool maps to no part in the scene plays no tool animation.
import type { Anim, Vec3 } from "../api/contracts";

export type ToolAnim = "screwdriver_spin" | "spudger_pry";

export const SPIN_TURNS = 3;
export const PRY_TILT_DEG = 12;
export const PRY_ROCKS = 2;

export function toolPartFor(
  toolAnim: Anim["tool_anim"],
  toolText: string | null | undefined,
  partIds: ReadonlySet<string>,
): string | null {
  const text = toolText?.trim() ?? "";
  let id: string | null = null;
  if (toolAnim === "screwdriver_spin" && /torx/i.test(text)) id = "torx_screwdriver";
  if (toolAnim === "spudger_pry" && text !== "") id = "spudger";
  return id && partIds.has(id) ? id : null;
}

/**
 * The tool's own axis to turn about, from the extents of its mesh in its local frame: a screwdriver spins about
 * its longest axis; a spudger rocks about its middle one (across the blade), which lifts and lowers the tip.
 */
export function toolAxis(extents: Vec3, toolAnim: ToolAnim): Vec3 {
  const order = [0, 1, 2].sort((a, b) => extents[b]! - extents[a]!);
  const axis = toolAnim === "screwdriver_spin" ? order[0]! : order[1]!;
  const out: Vec3 = [0, 0, 0];
  out[axis] = 1;
  return out;
}

/** Angle in radians at `fraction` (0..1) of the step. Both end where they start, so a snapped pose stays valid. */
export function toolAngle(toolAnim: ToolAnim, fraction: number): number {
  const f = Math.min(1, Math.max(0, fraction));
  if (toolAnim === "screwdriver_spin") return 2 * Math.PI * SPIN_TURNS * f;
  return ((PRY_TILT_DEG * Math.PI) / 180) * Math.sin(2 * Math.PI * PRY_ROCKS * f);
}
