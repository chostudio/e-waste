// The start screen's hero: the hand-modelled hard drive from the film (web/public/hero/drive.glb), opened up on the
// drawing sheet. Pure numbers only; HeroScene.tsx draws them. See docs/design/first-impression/review.md.

/** The hero drive's node names, with the film's variant prefix (vD_, vA_) taken off. */
export function partIdOf(node: string): string {
  const id = node.replace(/^v[A-Z]_/, "");
  return id === "base_detail" ? "base" : id;
}

/**
 * How far each part rises when the drive is fully opened, in millimetres, straight up. Straight up only: the
 * manual's diagonal explode vectors were written for its primitive stand-ins, and on these meshes they push the
 * head arm into the flex block. The board drops below the base. Parts not listed stay put.
 */
export const HERO_LIFT_MM: Readonly<Record<string, number>> = {
  pcb: -9,
  vcm_magnet_bottom: 10,
  head_arm: 27,
  head_flex_block: 27,
  head_dock: 27,
  platter_1: 45,
  vcm_top_plate: 57,
  platter_clamp: 60,
};

/** The drive's lowest point in its own frame: the board's underside, in millimetres. */
export const BOTTOM_MM = -1.6;

/** The little of a three.js node that restY needs. */
export interface Lifted {
  position: { y: number };
  userData: Record<string, unknown>;
}

/**
 * A node's height at rest, recorded the first time it is asked for. useGLTF caches the scene, so a remounted
 * start screen gets nodes the last visit left lifted; their position is no longer the rest height.
 */
export function restY(node: Lifted): number {
  if (typeof node.userData.heroRestY !== "number") node.userData.heroRestY = node.position.y;
  return node.userData.heroRestY as number;
}

/** A part's height offset at opening `s` (0 closed, 1 fully open), in millimetres. */
export function partLiftMm(id: string, s: number): number {
  return (HERO_LIFT_MM[id] ?? 0) * s;
}

/** How far to raise the whole drive at opening `s`, so its lowest point (the dropping board) stays on the bench. */
export function groupLiftMm(s: number): number {
  return -(BOTTOM_MM + Math.min(0, HERO_LIFT_MM.pcb ?? 0) * s);
}

/** The order parts leave in, outermost first; each starts STAGGER_S after the one before. */
export const OPEN_ORDER: readonly string[] = [
  "platter_clamp",
  "vcm_top_plate",
  "platter_1",
  "head_dock",
  "head_arm",
  "head_flex_block",
  "vcm_magnet_bottom",
  "pcb",
];

export const HOLD_S = 0.4;
export const MOVE_S = 1.6;
export const STAGGER_S = 0.07;

const easeInOutCubic = (x: number) => (x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2);

/**
 * The intro: the drive sits closed for HOLD_S, then each part opens over MOVE_S, STAGGER_S after the one before,
 * and holds open. Returns the part's opening (0 to 1) at `t` seconds; it never goes down.
 */
export function introAt(id: string, t: number): number {
  const rank = OPEN_ORDER.indexOf(id);
  if (rank < 0) return 0;
  const x = (t - HOLD_S - rank * STAGGER_S) / MOVE_S;
  return easeInOutCubic(Math.min(1, Math.max(0, x)));
}

/** When the intro is over, in seconds. */
export const INTRO_END_S = HOLD_S + (OPEN_ORDER.length - 1) * STAGGER_S + MOVE_S;

/**
 * The tags on the open drive: a letter (the pipeline's steps keep the numbers 1 to 5), the part's name, and where
 * the tag sits on the part, in millimetres in the part's own frame at rest. Each tag rides with its part.
 */
export const HERO_TAGS: readonly { id: string; letter: string; name: string; at: readonly [number, number, number] }[] = [
  // Just past each part's outer edge, so a tag never covers the part it names.
  { id: "platter_1", letter: "A", name: "Platter", at: [-88, 17, 10] },
  { id: "head_arm", letter: "B", name: "Head arm", at: [52, 21, -40] },
  { id: "vcm_top_plate", letter: "C", name: "Magnet plate", at: [68, 24, 48] },
];

/** Tags show once their part is this far open, so they never crowd the closed drive. */
export const TAG_FROM = 0.55;

/** One slow turn of the open drive after the intro, then it stops: no endless motion (WCAG 2.2.2). */
export const SPIN_RAD_PER_S = 0.25;
export const SPIN_S = 20;
