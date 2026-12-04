// Camera presets: the manifest's `cameras` hold {position, target} in manifest space (mm, Z up).
import type { CameraPreset, ManifestPart, Vec3 } from "../api/contracts";
import { toScene } from "./coords";
import { add, cross, dot, length, normalize, scale, sub } from "./math";

export const FOV_DEG = 40;

export interface SceneCamera {
  position: Vec3;
  target: Vec3;
}

export function presetToScene(preset: CameraPreset): SceneCamera {
  return { position: toScene(preset.position), target: toScene(preset.target) };
}

/** A ball in manifest space (mm) that the camera must keep in view. */
export interface Sphere {
  centre: Vec3;
  radius: number;
}

/** The camera stands this much further back than the tightest fit, so the subject keeps room around it. */
export const FRAME_MARGIN = 1.1;
/** A step never zooms in closer than this share of the whole scene, so the user keeps their bearings. */
export const MIN_CONTEXT = 0.3;
/** Where the camera stands when a preset gives no direction: front, right and above. */
const DEFAULT_DIRECTION: Vec3 = normalize([0.8, -1, 0.9]);

/** The ball around a part's box. */
export function partSphere(part: ManifestPart, offset: Vec3 = [0, 0, 0]): Sphere {
  const { min, max } = part.bbox_mm;
  return { centre: add(scale(add(min, max), 0.5), offset), radius: length(sub(max, min)) / 2 };
}

/** One ball that holds every given ball: centred on the middle of their box. */
export function enclose(spheres: readonly Sphere[]): Sphere {
  if (spheres.length === 0) return { centre: [0, 0, 0], radius: 1 };
  const min: Vec3 = [Infinity, Infinity, Infinity];
  const max: Vec3 = [-Infinity, -Infinity, -Infinity];
  for (const { centre, radius } of spheres) {
    for (let axis = 0; axis < 3; axis++) {
      min[axis] = Math.min(min[axis]!, centre[axis]! - radius);
      max[axis] = Math.max(max[axis]!, centre[axis]! + radius);
    }
  }
  const centre = scale(add(min, max), 0.5);
  const radius = Math.max(...spheres.map((each) => length(sub(each.centre, centre)) + each.radius));
  return { centre, radius };
}

/**
 * How far back the camera stands so a ball of `radius` fits the view. `aspect` is width over height: on a phone
 * held upright the view is narrower than it is tall, and the width decides.
 */
export function fitDistance(radius: number, aspect: number, fovDeg = FOV_DEG): number {
  const half = ((fovDeg / 2) * Math.PI) / 180;
  const narrow = aspect >= 1 ? half : Math.atan(Math.tan(half) * aspect);
  return radius / Math.sin(narrow);
}

/**
 * How far from `target` the camera stands, on the side `direction` (a unit vector), so that every ball is
 * inside the view. A ball of radius r that sits x off the view's axis is inside the side of the view with half
 * angle h when it is at least x / tan h + r / sin h in front of the camera.
 */
export function fitBalls(
  balls: readonly Sphere[],
  target: Vec3,
  direction: Vec3,
  aspect: number,
  fovDeg = FOV_DEG,
): number {
  const halfV = ((fovDeg / 2) * Math.PI) / 180;
  const halfH = Math.atan(Math.tan(halfV) * aspect);
  // The screen's own right and up. The device's Z is "up" on screen as long as the view has any tilt at all,
  // as the camera controls have it; only a view exactly along Z needs another axis.
  const worldUp: Vec3 = Math.hypot(direction[0], direction[1]) > 1e-9 ? [0, 0, 1] : [0, 1, 0];
  const right = normalize(cross(worldUp, direction));
  const up = cross(direction, right);
  let distance = 0;
  for (const { centre, radius } of balls) {
    const from = sub(centre, target);
    const towards = dot(from, direction);
    const across = Math.abs(dot(from, right)) / Math.tan(halfH) + radius / Math.sin(halfH);
    const along = Math.abs(dot(from, up)) / Math.tan(halfV) + radius / Math.sin(halfV);
    distance = Math.max(distance, towards + across, towards + along);
  }
  return distance;
}

/**
 * The camera for a subject, given as the balls it must hold: it looks from the preset's side, at the subject's
 * middle, from as far as the subject needs to fit this screen. A manifest preset stands at a fixed offset, which
 * on an upright phone shows a blank close-up of a wide part and loses a part that moves; only its direction is
 * kept. `sceneRadius` is the radius of the whole scene.
 */
export function frame(
  balls: readonly Sphere[],
  sceneRadius: number,
  aspect: number,
  preset?: CameraPreset,
  fovDeg = FOV_DEG,
): CameraPreset {
  const offset = preset ? sub(preset.position, preset.target) : DEFAULT_DIRECTION;
  const direction = length(offset) > 0 ? normalize(offset) : DEFAULT_DIRECTION;
  const target = enclose(balls).centre;
  const distance = Math.max(
    fitBalls(balls, target, direction, aspect, fovDeg) * FRAME_MARGIN,
    fitDistance(sceneRadius * MIN_CONTEXT, aspect, fovDeg),
  );
  return { target, position: add(target, scale(direction, distance)) };
}

/** The open part of the canvas never counts as less than this share of its height. */
export const MIN_OPEN = 0.45;

/**
 * The part of the canvas a panel over its lower edge leaves open, as a view of its own: the canvas fills the
 * screen and the step panel lies over its bottom, so a subject framed in the whole canvas ends up half under
 * the panel. Frame with this view's `aspect` and `fovDeg`, then move the camera down by `focalShift`: the subject
 * then sits in the middle of the open part.
 */
export interface OpenView {
  /** Width over height of the open part. */
  aspect: number;
  /** The vertical angle of view of the open part, in degrees. */
  fovDeg: number;
  /** How far the open part's middle sits above the canvas's middle, as a share of the canvas's half height. */
  lift: number;
}

/** `covered` is how many pixels of the canvas's height the panel hides. */
export function openView(width: number, height: number, covered: number, fovDeg = FOV_DEG): OpenView {
  const tall = Math.max(1, height);
  const open = Math.min(tall, Math.max(tall * MIN_OPEN, tall - Math.max(0, covered)));
  const half = ((fovDeg / 2) * Math.PI) / 180;
  return {
    aspect: Math.max(1, width) / open,
    fovDeg: (2 * Math.atan((Math.tan(half) * open) / tall) * 180) / Math.PI,
    lift: (tall - open) / tall,
  };
}

/** How far to move the camera down, in the units of `distance` (camera to target), for `view`. */
export function focalShift(view: OpenView, distance: number, fovDeg = FOV_DEG): number {
  return view.lift * distance * Math.tan(((fovDeg / 2) * Math.PI) / 180);
}

/**
 * Where the finished build is seen from: nearly straight onto its face, a little from the front and right, so a
 * clock reads as a round dial, as it will hang on a wall.
 */
export const FINISHED_SIDE: CameraPreset = { position: normalize([0.12, -0.3, 1.3]), target: [0, 0, 0] };

/** A front-right-above view (like the manifest's iso_front presets) that frames every part's home box. */
export function overviewCamera(parts: readonly ManifestPart[], fovDeg = FOV_DEG): CameraPreset {
  const min: Vec3 = [Infinity, Infinity, Infinity];
  const max: Vec3 = [-Infinity, -Infinity, -Infinity];
  for (const part of parts) {
    for (let axis = 0; axis < 3; axis++) {
      min[axis] = Math.min(min[axis]!, part.bbox_mm.min[axis]!);
      max[axis] = Math.max(max[axis]!, part.bbox_mm.max[axis]!);
    }
  }
  const target = scale(add(min, max), 0.5);
  const radius = Math.max(1, length(sub(max, min)) / 2);
  const distance = radius / Math.sin(((fovDeg / 2) * Math.PI) / 180);
  const position = add(target, scale(normalize([0.8, -1, 0.9]), distance));
  return { position, target };
}
