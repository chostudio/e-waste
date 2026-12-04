import { describe, expect, it } from "vitest";
import type { Vec3 } from "../api/contracts";
import { demoManifest } from "../test/fixtures";
import {
  enclose,
  FINISHED_SIDE,
  FOV_DEG,
  FRAME_MARGIN,
  fitBalls,
  fitDistance,
  focalShift,
  frame,
  MIN_CONTEXT,
  MIN_OPEN,
  openView,
  partSphere,
  type Sphere,
} from "./camera";
import { cross, dot, length, normalize, sub } from "./math";

const manifest = demoManifest();
const part = (id: string) => manifest.parts.find((each) => each.id === id)!;

const halfV = ((FOV_DEG / 2) * Math.PI) / 180;
const halfH = (aspect: number) => Math.atan(Math.tan(halfV) * aspect);
const halfNarrow = (aspect: number) => (aspect >= 1 ? halfV : halfH(aspect));

/**
 * How far inside each side of the view a ball is, in mm (negative: it sticks out), for a camera at `position`
 * that looks at `target`. Worked out from the view's four side planes, not from the fitting formula.
 */
function room(ball: Sphere, position: Vec3, target: Vec3, aspect: number): number {
  const forward = normalize(sub(target, position));
  // As the camera controls do: the device's Z is "up" on screen unless the view runs exactly along it.
  const worldUp: Vec3 = Math.hypot(forward[0], forward[1]) > 1e-9 ? [0, 0, 1] : [0, 1, 0];
  const right = normalize(cross(forward, worldUp));
  const up = cross(right, forward);
  const from = sub(ball.centre, position);
  const depth = dot(from, forward);
  const sides: [number, number][] = [
    [dot(from, right), halfH(aspect)],
    [-dot(from, right), halfH(aspect)],
    [dot(from, up), halfV],
    [-dot(from, up), halfV],
  ];
  return Math.min(...sides.map(([across, half]) => depth * Math.sin(half) - across * Math.cos(half) - ball.radius));
}

describe("framing", () => {
  it("fits one ball inside the narrower side of the view", () => {
    for (const aspect of [0.46, 0.6, 1, 1.78]) {
      const distance = fitDistance(89, aspect);
      expect(Math.asin(89 / distance)).toBeCloseTo(halfNarrow(aspect), 6);
    }
    // An upright phone needs to stand further back than a wide screen for the same subject.
    expect(fitDistance(89, 0.46)).toBeGreaterThan(fitDistance(89, 1.78) * 1.5);
  });

  it("holds every ball it is given", () => {
    const balls: Sphere[] = [partSphere(part("lid")), partSphere(part("lid"), [0, 0, 100]), partSphere(part("pcb"))];
    const all = enclose(balls);
    for (const ball of balls) {
      expect(length(sub(ball.centre, all.centre)) + ball.radius).toBeLessThanOrEqual(all.radius + 1e-9);
    }
  });

  it("stands just far enough for every ball to be in view, from any side and on any screen", () => {
    const balls: Sphere[] = [
      partSphere(part("lid")),
      partSphere(part("lid"), [0, 0, 100]),
      partSphere(part("torx_screwdriver")),
      partSphere(part("inv_aa_battery")),
    ];
    const target = enclose(balls).centre;
    // The last two are nearly straight down, where the screen's "up" still comes from the small tilt.
    const sides: Vec3[] = [[0.8, -1, 0.9], [0, 0, 1], [-150, 190, -140], [1, 0, 0], [0, -20, 230], [5, 0, 230]];
    for (const side of sides.map(normalize)) {
      for (const aspect of [0.46, 1, 1.78]) {
        const distance = fitBalls(balls, target, side, aspect);
        const position = [0, 1, 2].map((i) => target[i]! + side[i]! * distance) as Vec3;
        const rooms = balls.map((ball) => room(ball, position, target, aspect));
        // Nothing sticks out, and the tightest ball touches a side: one step closer would cut it.
        expect(Math.min(...rooms)).toBeGreaterThan(-1e-6);
        expect(Math.min(...rooms)).toBeLessThan(1e-6);
      }
    }
  });

  it("keeps the preset's side, aims at the subject and leaves room around it", () => {
    const preset = manifest.cameras[manifest.steps[1]!.camera]!;
    const balls = [partSphere(part("lid")), partSphere(part("lid"), [0, 0, 100])];
    const view = frame(balls, 200, 0.46, preset);
    expect(view.target).toEqual(enclose(balls).centre);
    const side = normalize(sub(view.position, view.target));
    const presetSide = normalize(sub(preset.position, preset.target));
    side.forEach((value, i) => expect(value).toBeCloseTo(presetSide[i]!, 6));
    const distance = length(sub(view.position, view.target));
    expect(distance).toBeCloseTo(fitBalls(balls, view.target, presetSide, 0.46) * FRAME_MARGIN, 6);
    for (const ball of balls) expect(room(ball, view.position, view.target, 0.46)).toBeGreaterThan(0);
    // The manifest's own offset, made for a wide screen, is too close for this phone: the lid would be cut.
    expect(room(balls[1]!, preset.position, preset.target, 0.46)).toBeLessThan(0);
  });

  it("never zooms in on a small part so far that the device around it is lost", () => {
    const dock = partSphere(part("head_dock"));
    const view = frame([dock], 200, 1.5, manifest.cameras[manifest.steps[2]!.camera]);
    const distance = length(sub(view.position, view.target));
    expect(distance).toBeCloseTo(fitDistance(200 * MIN_CONTEXT, 1.5), 6);
    expect(distance).toBeGreaterThan(fitDistance(dock.radius, 1.5) * FRAME_MARGIN);
  });

  it("falls back to a front view when the preset gives no direction", () => {
    const here: Vec3 = [1, 2, 3];
    const ball = { centre: here, radius: 50 };
    const view = frame([ball], 100, 1, { position: here, target: here });
    const side = normalize(sub(view.position, view.target));
    expect(side[1]).toBeLessThan(0);
    expect(side[2]).toBeGreaterThan(0);
    expect(frame([ball], 100, 1).position).toEqual(view.position);
  });
});

/**
 * How far inside the part of a `width` x `height` canvas above a panel `covered` pixels tall a ball is, in mm
 * (negative: it sticks out), for a camera at `position` looking at `target` and then moved down by `shift`.
 * Worked out from the open part's four side planes: the canvas's own top and sides, and the panel's top edge.
 */
function openRoom(ball: Sphere, position: Vec3, target: Vec3, width: number, height: number, covered: number, shift: number) {
  const forward = normalize(sub(target, position));
  const worldUp: Vec3 = Math.hypot(forward[0], forward[1]) > 1e-9 ? [0, 0, 1] : [0, 1, 0];
  const right = normalize(cross(forward, worldUp));
  const up = cross(right, forward);
  const from = sub(ball.centre, sub(position, [up[0] * shift, up[1] * shift, up[2] * shift]));
  const depth = dot(from, forward);
  const across = dot(from, right);
  const high = dot(from, up);
  const sideHalf = halfH(width / height);
  // The panel's top edge, as an angle from the view's axis: below the axis unless the panel covers over half.
  const edge = Math.atan(Math.tan(halfV) * (1 - (2 * (height - covered)) / height));
  return Math.min(
    depth * Math.sin(sideHalf) - across * Math.cos(sideHalf) - ball.radius,
    depth * Math.sin(sideHalf) + across * Math.cos(sideHalf) - ball.radius,
    depth * Math.sin(halfV) - high * Math.cos(halfV) - ball.radius,
    high * Math.cos(edge) - depth * Math.sin(edge) - ball.radius,
  );
}

describe("framing above the step panel", () => {
  it("is the whole canvas when nothing covers it", () => {
    const view = openView(1496, 760, 0);
    expect(view.aspect).toBeCloseTo(1496 / 760, 9);
    expect(view.fovDeg).toBeCloseTo(FOV_DEG, 9);
    expect(view.lift).toBe(0);
    expect(focalShift(view, 500)).toBe(0);
  });

  it("never counts less than MIN_OPEN of the canvas as open, however far the panel is pulled up", () => {
    expect(openView(390, 844, 844).lift).toBeCloseTo(1 - MIN_OPEN, 9);
    expect(openView(390, 844, 2000).aspect).toBeCloseTo(390 / (844 * MIN_OPEN), 9);
  });

  it("keeps every part, framed on its own or with the whole device, in the part the panel leaves open", () => {
    const cases: [number, number, number][] = [
      [390, 844, 200],
      [1496, 760, 190],
      [1280, 800, 0],
      [390, 844, 500],
    ];
    const subjects: Sphere[][] = [
      ...manifest.parts.map((each) => [partSphere(each)]),
      manifest.parts.map((each) => partSphere(each)),
    ];
    for (const [width, height, covered] of cases) {
      const open = openView(width, height, covered);
      for (const balls of subjects) {
        const view = frame(balls, 200, open.aspect, manifest.cameras[manifest.steps[0]!.camera], open.fovDeg);
        const shift = focalShift(open, length(sub(view.position, view.target)));
        const free = height - Math.min(covered, height * (1 - MIN_OPEN));
        for (const ball of balls) {
          expect(openRoom(ball, view.position, view.target, width, height, height - free, shift)).toBeGreaterThan(0);
        }
      }
    }
  });

  it("puts the subject's middle in the middle of the open part", () => {
    const open = openView(390, 844, 200);
    const ball = partSphere(part("platter_1"));
    const view = frame([ball], 200, open.aspect, FINISHED_SIDE, open.fovDeg);
    const distance = length(sub(view.position, view.target));
    // Moving the camera down by the shift raises the target on screen by the same share of the half height.
    const raised = focalShift(open, distance) / (distance * Math.tan(halfV));
    expect(raised).toBeCloseTo(200 / 844, 9);
    // The finish looks onto the build from above and in front.
    const side = normalize(sub(view.position, view.target));
    expect(side[2]).toBeGreaterThan(0.7);
    expect(side[1]).toBeLessThan(0);
  });
});
