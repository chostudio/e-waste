import { describe, expect, it } from "vitest";
import type { Vec3 } from "../api/contracts";
import { demoManifest, glbNodes } from "../test/fixtures";
import { presetToScene } from "./camera";
import { directionToScene, fromScene, quatToScene, toScene } from "./coords";
import { axisAngle, type Quat, rotate } from "./math";
import { bboxCentre } from "./pose";

function expectVec(actual: readonly number[], expected: readonly number[], digits = 6) {
  actual.forEach((value, i) => expect(value, `component ${i} of [${actual}]`).toBeCloseTo(expected[i]!, digits));
}

describe("manifest space (mm, Z up) to scene space (m, Y up)", () => {
  it("maps x, y, z to x, z, -y and millimetres to metres", () => {
    expectVec(toScene([1000, 2000, 3000]), [1, 3, -2]);
    expectVec(toScene([-20, -150, 18.135]), [-0.02, 0.018135, 0.15]);
    expectVec(directionToScene([0, 0, 1]), [0, 1, 0]);
  });

  it("comes back from scene space to the same manifest point", () => {
    expectVec(fromScene([1, 3, -2]), [1000, 2000, 3000]);
    expectVec(fromScene(toScene([-20, -150, 18.135])), [-20, -150, 18.135]);
  });

  it("places every part's GLB node at its manifest bounding-box centre", () => {
    // The real baked model: each node origin is its part's box centre, so the conversion must agree with it.
    const nodes = glbNodes("fixtures/demo/model/model.glb");
    for (const part of demoManifest().parts) {
      const node = nodes.get(part.node_name);
      expect(node, part.id).toBeDefined();
      expectVec(node!.translation, toScene(bboxCentre(part)), 4);
    }
  });

  it("turns a rotation about manifest +Z into one about scene +Y by the same angle", () => {
    const q = quatToScene(axisAngle([0, 0, 1], 0.7));
    const expected: Quat = axisAngle([0, 1, 0], 0.7);
    expectVec(q, expected);
  });

  it("commutes with rotating: convert-then-rotate equals rotate-then-convert", () => {
    const q = axisAngle([0.3, -0.5, 0.8], 1.1);
    const v: Vec3 = [12, -40, 7];
    expectVec(rotate(quatToScene(q), toScene(v)), toScene(rotate(q, v)));
  });

  it("converts a camera preset", () => {
    const scene = presetToScene({ position: [130, -340, 158.135], target: [-20, -150, 18.135] });
    expectVec(scene.position, [0.13, 0.158135, 0.34]);
    expectVec(scene.target, [-0.02, 0.018135, 0.15]);
  });
});
