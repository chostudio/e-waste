// The pose model: where every part is after any number of manual steps, in manifest space (mm, Z up).
// No three.js and no browser, so it is tested directly against the demo manifest.
//
// Rules, from the StepGraph and ModelManifest contracts:
// - Steps are cumulative. A translate moves its target by vector_mm from wherever the target is now.
// - A rotate turns its target by angle_deg about `axis` through the target's current centre.
// - A part with a parent follows every move of its parent (and of the parent's parent).
// - `none` moves nothing; fade_out and fade_in change only opacity.
// - Each part's GLB node origin is its bounding-box centre, so a part's pose is a rigid motion applied to its
//   home placement, and its centre after k steps is that motion applied to the home centre.
import type { Anim, ManifestPart, ModelManifest, Vec3 } from "../api/contracts";
import { add, axisAngle, IDENTITY, multiply, type Quat, rotate, scale, sub, ZERO } from "./math";

/** Offset per unit of the explode slider, along each part's explode_vector (schema: vector x 80 mm x slider). */
export const EXPLODE_MM = 80;
/** Opacity of a part an earlier step already dealt with. */
export const GHOST_OPACITY = 0.12;

/** A rigid motion in manifest space: a home point p goes to rotate(q, p) + t. */
export interface Rigid {
  q: Quat;
  t: Vec3;
}

export const IDENTITY_RIGID: Rigid = { q: IDENTITY, t: ZERO };

export const applyRigid = (r: Rigid, p: Vec3): Vec3 => add(rotate(r.q, p), r.t);

/** The motion `a` applied after the motion `b`. */
export function compose(a: Rigid, b: Rigid): Rigid {
  return { q: multiply(a.q, b.q), t: add(rotate(a.q, b.t), a.t) };
}

export type Phase = "teardown" | "build";

export interface PartModel {
  id: string;
  homeCentre: Vec3;
  parent: string | null;
  explode: Vec3;
}

export interface StepModel {
  id: string;
  phase: Phase;
  anim: Anim;
}

export interface Model {
  /** In manifest order. */
  parts: Map<string, PartModel>;
  children: Map<string, string[]>;
  steps: StepModel[];
}

export interface Pose {
  rigid: Record<string, Rigid>;
  /** 1 is solid, 0 is invisible. Ghosting is applied later, by displayOpacity. */
  opacity: Record<string, number>;
}

export function bboxCentre(part: ManifestPart): Vec3 {
  const { min, max } = part.bbox_mm;
  return [(min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2];
}

/** An item of the user's inventory: it rests on the bench until a build step uses it. */
export const isInventory = (partId: string): boolean => partId.startsWith("inv_");

export function phaseOf(stepId: string): Phase {
  return stepId.startsWith("build_") ? "build" : "teardown";
}

/**
 * The manifest itself has no parent links; they come from the GLB node tree (or the ScenePlan). A parent that is
 * not a manifest part, or one that would close a loop, is dropped.
 */
export function buildModel(manifest: ModelManifest, parents: Record<string, string | null | undefined> = {}): Model {
  const parts = new Map<string, PartModel>();
  for (const part of manifest.parts) {
    parts.set(part.id, { id: part.id, homeCentre: bboxCentre(part), parent: null, explode: part.explode_vector });
  }
  for (const part of parts.values()) {
    const parent = parents[part.id];
    if (!parent || !parts.has(parent) || parent === part.id) continue;
    let walker: string | null = parent;
    let loops = false;
    while (walker) {
      if (walker === part.id) {
        loops = true;
        break;
      }
      walker = parts.get(walker)?.parent ?? null;
    }
    if (!loops) part.parent = parent;
  }
  const children = new Map<string, string[]>();
  for (const part of parts.values()) {
    if (!part.parent) continue;
    children.set(part.parent, [...(children.get(part.parent) ?? []), part.id]);
  }
  const steps = manifest.steps.map((step) => ({ id: step.id, phase: phaseOf(step.id), anim: step.anim }));
  return { parts, children, steps };
}

/** Every part below `id` in the parent tree, depth first. */
export function descendants(model: Model, id: string): string[] {
  const out: string[] = [];
  const visit = (parent: string) => {
    for (const child of model.children.get(parent) ?? []) {
      out.push(child);
      visit(child);
    }
  };
  visit(id);
  return out;
}

/** The parts above `id` in the parent tree, nearest first. */
function ancestors(model: Model, id: string): string[] {
  const out: string[] = [];
  for (let up = model.parts.get(id)?.parent; up; up = model.parts.get(up)?.parent) out.push(up);
  return out;
}

/** The part and everything that moves with it. */
export function subtree(model: Model, id: string): string[] {
  return [id, ...descendants(model, id)];
}

export function initialPose(model: Model): Pose {
  const rigid: Record<string, Rigid> = {};
  const opacity: Record<string, number> = {};
  for (const id of model.parts.keys()) {
    rigid[id] = IDENTITY_RIGID;
    // A part whose first fade is a fade_in is not there until that step. A fade acts on the target's whole
    // subtree (see applyStep), so the first fade aimed at the part or at one of its ancestors decides.
    const lineage = new Set([id, ...ancestors(model, id)]);
    const firstFade = model.steps.find(
      (step) => lineage.has(step.anim.target) && (step.anim.type === "fade_in" || step.anim.type === "fade_out"),
    );
    opacity[id] = firstFade?.anim.type === "fade_in" ? 0 : 1;
  }
  return { rigid, opacity };
}

export function centreOf(model: Model, pose: Pose, id: string): Vec3 {
  const part = model.parts.get(id);
  if (!part) throw new Error(`no part ${id}`);
  return applyRigid(pose.rigid[id] ?? IDENTITY_RIGID, part.homeCentre);
}

/** The world motion a step applies to its target's subtree when it is `fraction` done, or null for none. */
export function stepMotion(model: Model, pose: Pose, anim: Anim, fraction: number): Rigid | null {
  if (!model.parts.has(anim.target)) return null;
  if (anim.type === "translate" && anim.vector_mm) {
    return { q: IDENTITY, t: scale(anim.vector_mm, fraction) };
  }
  if (anim.type === "rotate" && anim.axis && anim.angle_deg !== undefined) {
    const q = axisAngle(anim.axis, ((anim.angle_deg * Math.PI) / 180) * fraction);
    const pivot = centreOf(model, pose, anim.target);
    // p -> q (p - pivot) + pivot
    return { q, t: sub(pivot, rotate(q, pivot)) };
  }
  return null;
}

/** The pose after step `index` has run `fraction` of the way (0..1) from `pose`. */
export function applyStep(model: Model, pose: Pose, index: number, fraction: number): Pose {
  const step = model.steps[index];
  if (!step || !model.parts.has(step.anim.target)) return pose;
  const moved = subtree(model, step.anim.target);
  const rigid = { ...pose.rigid };
  const opacity = { ...pose.opacity };
  const motion = stepMotion(model, pose, step.anim, fraction);
  for (const id of moved) {
    if (motion) rigid[id] = compose(motion, rigid[id] ?? IDENTITY_RIGID);
    if (step.anim.type === "fade_out") opacity[id] = 1 - fraction;
    if (step.anim.type === "fade_in") opacity[id] = fraction;
  }
  return { rigid, opacity };
}

/** The pose once the first `count` steps have run in full (0 is the assembled device). */
export function poseAfter(model: Model, count: number): Pose {
  let pose = initialPose(model);
  for (let i = 0; i < Math.min(count, model.steps.length); i++) pose = applyStep(model, pose, i, 1);
  return pose;
}

/** The pose while step `index` is `fraction` done: steps before it in full, then part of this one. */
export function poseDuring(model: Model, index: number, fraction: number): Pose {
  return applyStep(model, poseAfter(model, index), index, fraction);
}

/** Explode offset of a part in manifest space: its own vector plus its ancestors', x 80 mm x slider. */
export function explodeOffset(model: Model, id: string, slider: number): Vec3 {
  let offset: Vec3 = ZERO;
  let walker = model.parts.get(id);
  while (walker) {
    offset = add(offset, scale(walker.explode, EXPLODE_MM * slider));
    walker = walker.parent ? model.parts.get(walker.parent) : undefined;
  }
  return offset;
}

/**
 * Parts shown at GHOST_OPACITY while step `index` plays (-1: the overview, nothing ghosted).
 * Teardown: every part an earlier teardown step moved or faded, with what moves along with it, and every part
 * that only build steps use (the extras on the bench).
 * Build: every part no build step touches (the rest of the drive, the tools).
 * The current step's target and what moves with it are never ghosted.
 */
export function ghostedParts(model: Model, index: number): Set<string> {
  const step = model.steps[index];
  if (!step) return new Set();
  const ghosts = new Set<string>();
  if (step.phase === "teardown") {
    for (const earlier of model.steps.slice(0, index)) {
      if (earlier.phase !== "teardown" || earlier.anim.type === "none") continue;
      if (!model.parts.has(earlier.anim.target)) continue;
      for (const id of subtree(model, earlier.anim.target)) ghosts.add(id);
    }
    // What only the build uses waits on the bench: see-through, so the device is what the eye lands on.
    const touched = (phase: Phase) =>
      new Set(
        model.steps
          .filter((each) => each.phase === phase && model.parts.has(each.anim.target))
          .flatMap((each) => subtree(model, each.anim.target)),
      );
    const inTeardown = touched("teardown");
    // Only what the user brings (inv_ ids): a device part that a build step reuses is still in the device.
    for (const id of touched("build")) if (isInventory(id) && !inTeardown.has(id)) ghosts.add(id);
  } else {
    const inBuild = buildParts(model);
    for (const id of model.parts.keys()) if (!inBuild.has(id)) ghosts.add(id);
  }
  if (model.parts.has(step.anim.target)) {
    for (const id of subtree(model, step.anim.target)) ghosts.delete(id);
  }
  return ghosts;
}

/**
 * Every part the build steps up to and including step `index` move or fade, with what moves along with them:
 * what is built so far. With no index, the whole build.
 */
export function buildParts(model: Model, index = model.steps.length - 1): Set<string> {
  const parts = new Set<string>();
  for (const step of model.steps.slice(0, index + 1)) {
    if (step.phase !== "build" || !model.parts.has(step.anim.target)) continue;
    for (const id of subtree(model, step.anim.target)) parts.add(id);
  }
  return parts;
}

export function displayOpacity(opacity: number, ghosted: boolean): number {
  return ghosted ? Math.min(opacity, GHOST_OPACITY) : opacity;
}

/** Smooth start and stop for a step's motion. */
export function easeInOut(t: number): number {
  const c = Math.min(1, Math.max(0, t));
  return c < 0.5 ? 2 * c * c : 1 - (-2 * c + 2) ** 2 / 2;
}
