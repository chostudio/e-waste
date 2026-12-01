// How each part is shaded. The GLB carries nine plain materials (blender/worker.py, MATERIALS): a colour, a
// metalness and a roughness each, tuned for a quick grey render. Under a studio's light they read as grey slabs,
// so the viewer replaces their values by name when the model loads. The model files stay as they are.

/** Red, green and blue, each 0..1, in linear light: what a three.js material colour holds. */
export type Rgb = [number, number, number];

/**
 * What the surface carries beside its plain values: fine streaks along the part (brushed), an even grain (cast),
 * a paper label with grey bars, or a circuit board's traces and pads.
 */
export type Surface = "plain" | "brushed" | "cast" | "label" | "board";

export interface Finish {
  color: Rgb;
  metalness: number;
  roughness: number;
  /** How strongly the part mirrors the studio; 1 is the physical amount. */
  reflection: number;
  surface: Surface;
}

/** How light a colour is to the eye, 0..1 (Rec. 709 weights on linear light). */
export function luminance(color: Rgb): number {
  return 0.2126 * color[0] + 0.7152 * color[1] + 0.0722 * color[2];
}

type Recipe = Omit<Finish, "surface"> & { surface?: Surface };

const BY_MATERIAL: Record<string, Recipe> = {
  // The lid and the arm: bright satin metal. The streaks lower the roughness in lines (finish.ts).
  aluminium_brushed: { color: [0.8, 0.81, 0.83], metalness: 1, roughness: 0.44, reflection: 1, surface: "brushed" },
  // The platter is a mirror: nothing painted on it, it shows the studio.
  aluminium_mirror: { color: [0.95, 0.96, 0.97], metalness: 1, roughness: 0.04, reflection: 1 },
  steel: { color: [0.62, 0.63, 0.66], metalness: 1, roughness: 0.27, reflection: 1 },
  // Nickel-plated plates: warmer and shinier than the aluminium beside them, so they are not one more grey slab.
  magnet_grey: { color: [0.78, 0.73, 0.64], metalness: 1, roughness: 0.17, reflection: 1 },
  brass: { color: [0.8, 0.61, 0.27], metalness: 1, roughness: 0.3, reflection: 1 },
  pcb_green: { color: [0.03, 0.26, 0.095], metalness: 0, roughness: 0.36, reflection: 1, surface: "board" },
  // Lifted from the model's near-black, with a sheen: a black part keeps its shape instead of being a hole.
  plastic_black: { color: [0.06, 0.061, 0.066], metalness: 0, roughness: 0.42, reflection: 1 },
  // Off-white, not white: a white label under the key light is the first thing to blow out.
  plastic_white: { color: [0.7, 0.7, 0.69], metalness: 0, roughness: 0.62, reflection: 0.8 },
  rubber: { color: [0.035, 0.035, 0.036], metalness: 0, roughness: 0.85, reflection: 0.8 },
};

/**
 * The body of a drive is dark cast metal, though the model gives it the lid's material. Graphite, not black: on
 * a dark bench a black body is a hole. Partly metal only, so the lamps give its walls some shade of their own.
 */
const BODY: Recipe = { color: [0.1, 0.105, 0.115], metalness: 0.35, roughness: 0.5, reflection: 1, surface: "cast" };

/** The body's parts are named `base` and `base_...` in the model's templates. */
const isBody = (partId: string) => /^base(_|$)/.test(partId);
const isLabel = (partId: string) => /(^|_)label(_|$)/.test(partId);

/**
 * The finish of a part, by the name of its material in the GLB and the part's id; null for a material the
 * worker did not write (a tool's own textured material), which stays as the file has it.
 */
export function finishFor(materialName: string, partId: string): Finish | null {
  // hasOwn: a material named "constructor" is not one of the worker's.
  if (!Object.hasOwn(BY_MATERIAL, materialName)) return null;
  const recipe = materialName === "aluminium_brushed" && isBody(partId) ? BODY : BY_MATERIAL[materialName]!;
  let surface = recipe.surface ?? "plain";
  if (materialName === "plastic_white" && isLabel(partId)) surface = "label";
  return { ...recipe, color: [...recipe.color], surface };
}
