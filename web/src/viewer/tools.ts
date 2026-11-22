// Tool animations. A StepGraph step names its tool only as free text, so the viewer finds the tool's scene part
// through the tool table of the modeler spec input (docs/kiro-inputs/modeler.md, "Tools"):
//   screwdriver_spin + tool text containing "torx" (any case) -> torx_screwdriver
//   spudger_pry      + any tool text                          -> spudger
// A step whose tool maps to no part in the scene plays no tool animation.
import type { Anim, Vec3 } from "../api/contracts";
import { toScene } from "./coords";
import { add, fromTo, type Quat, scale } from "./math";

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

/**
 * Which way a tool's working end points along `axis` of its own frame: 1 or -1. The handle is the thick end, so
 * the tip is the end whose points stay closer to the axis; only the last sixth of the tool at each end is
 * measured, because a handle may reach past the middle. `positions` is the mesh's x, y, z list; the tool's
 * origin is the middle of its box. A tool that is the same at both ends gets 1.
 */
export function tipSign(positions: ArrayLike<number>, axis: 0 | 1 | 2): 1 | -1 {
  const [u, v] = [0, 1, 2].filter((each) => each !== axis) as [number, number];
  const low = [Infinity, Infinity, Infinity];
  const high = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < positions.length; i += 3) {
    for (let each = 0; each < 3; each++) {
      low[each] = Math.min(low[each]!, positions[i + each]!);
      high[each] = Math.max(high[each]!, positions[i + each]!);
    }
  }
  const end = (high[axis]! - low[axis]!) / 6;
  const [midU, midV] = [(low[u]! + high[u]!) / 2, (low[v]! + high[v]!) / 2];
  const reach = [0, 0]; // the widest point near the low end, and near the high end
  for (let i = 0; i < positions.length; i += 3) {
    const along = positions[i + axis]!;
    const width = Math.hypot(positions[i + u]! - midU, positions[i + v]! - midV);
    if (along <= low[axis]! + end) reach[0] = Math.max(reach[0]!, width);
    if (along >= high[axis]! - end) reach[1] = Math.max(reach[1]!, width);
  }
  return reach[0]! < reach[1]! - 1e-9 ? -1 : 1;
}

/** How far above the part a screwdriver's tip stops (scene units: metres), and how steeply a spudger leans in. */
export const TOOL_GAP = 0.002;
export const PRY_LEAN_DEG = 25;

export interface ToolWork {
  position: Vec3;
  quaternion: Quat;
  /** The tool's tip in the tool's own frame, from its origin: what stays on the spot while the tool rocks. */
  tip: Vec3;
}

/**
 * Where a tool works on a part, in scene space (metres, Y up), so the step shows which tool goes where. A
 * screwdriver stands on its tip over `spot`, the middle of the face the part is reached from. A spudger leans in
 * from the side with its tip on `spot`. `side` is 1 when that face is the part's top and -1 when it is the
 * underside (a part that comes out downwards, such as a board under the drive). `tipLocal` is the unit direction
 * of the tool's tip in its own frame, and `length` its size along that direction; the tool's origin is the
 * middle of its box.
 */
export function toolWork(toolAnim: ToolAnim, spot: Vec3, tipLocal: Vec3, length: number, side: 1 | -1 = 1): ToolWork {
  const lean = (PRY_LEAN_DEG * Math.PI) / 180;
  const spins = toolAnim === "screwdriver_spin";
  const tipWorld: Vec3 = spins ? [0, -side, 0] : [Math.cos(lean), -side * Math.sin(lean), 0];
  const tip: Vec3 = spins ? add(spot, [0, side * TOOL_GAP, 0]) : spot;
  return {
    position: add(tip, scale(tipWorld, -length / 2)),
    quaternion: fromTo(tipLocal, tipWorld),
    tip: scale(tipLocal, length / 2),
  };
}

/** The side a step's part is reached from: its underside (-1) when the step takes it out downwards, else 1. */
export function workSide(anim: Anim): 1 | -1 {
  return anim.type === "translate" && (anim.vector_mm?.[2] ?? 0) < 0 ? -1 : 1;
}

/** A tool as the loaded model gives it: its size along its own axes (metres) and its mesh's x, y, z list. */
export interface ToolShape {
  extents: Vec3;
  positions: ArrayLike<number>;
}

/**
 * The work of a step's tool on the step's part. `centre` is the part's middle before the step and `halfHeight`
 * half its height, both in manifest space (mm, Z up). The tool's tip is the thin end of its longest side.
 *
 * Not handled: a build step that uses a tool. It is planned like a teardown step, at the part's place before
 * the step and before the part moves, which is the wrong way round for a part that is being fastened. No
 * example manual has such a step yet.
 */
export function planWork(
  toolAnim: ToolAnim,
  anim: Anim,
  centre: Vec3,
  halfHeight: number,
  shape: ToolShape,
): ToolWork & { length: number } {
  const long = toolAxis(shape.extents, "screwdriver_spin");
  const axis = long.indexOf(1) as 0 | 1 | 2;
  const tipLocal = scale(long, tipSign(shape.positions, axis));
  const length = shape.extents[axis]!;
  const side = workSide(anim);
  const spot = toScene(add(centre, [0, 0, side * halfHeight]));
  return { ...toolWork(toolAnim, spot, tipLocal, length, side), length };
}
