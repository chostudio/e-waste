import { describe, expect, it } from "vitest";
import type { Vec3 } from "../api/contracts";
import { axisAngle, cross, dot, fromTo, IDENTITY, lerp, length, normalize, rotate, slerp } from "./math";

function expectVec(actual: readonly number[], expected: readonly number[]) {
  actual.forEach((value, i) => expect(value, `component ${i} of [${actual}]`).toBeCloseTo(expected[i]!, 9));
}

describe("the turn from one direction to another", () => {
  const pairs: [Vec3, Vec3][] = [
    [[0, 0, 1], [0, -1, 0]],
    [[0, 0, 2], [0.906, -0.423, 0]],
    [[1, 2, 3], [-3, 0.5, 1]],
    [[0, 1, 0], [0, 1, 0]],
  ];

  it("carries the first direction onto the second", () => {
    for (const [from, to] of pairs) expectVec(rotate(fromTo(from, to), normalize(from)), normalize(to));
  });

  it("turns half a turn for opposite directions, about an axis square to them", () => {
    // The step that takes the board out downwards stands a tool whose tip is its -Y end on that same tip.
    const opposite: [Vec3, Vec3][] = [
      [[0, -1, 0], [0, 1, 0]],
      [[1, 0, 0], [-1, 0, 0]],
      [[0, 0, 1], [0, 0, -1]],
      [[1, 1, 1], [-1, -1, -1]],
    ];
    for (const [from, to] of opposite) {
      const turn = fromTo(from, to);
      expectVec(rotate(turn, normalize(from)), normalize(to));
      // A half turn: w is 0, and the axis has no part along the direction.
      expect(turn[3]).toBeCloseTo(0, 9);
      expect(dot([turn[0], turn[1], turn[2]], normalize(from))).toBeCloseTo(0, 9);
      expect(length([turn[0], turn[1], turn[2]])).toBeCloseTo(1, 9);
    }
  });

  it("is no turn at all for the same direction", () => {
    expect(fromTo([0, 3, 0], [0, 1, 0])).toEqual(IDENTITY);
  });
});

describe("blending", () => {
  it("goes part of the way between two rotations, along the shorter arc", () => {
    const quarter = axisAngle([0, 0, 1], Math.PI / 2);
    expectVec(slerp(IDENTITY, quarter, 0), IDENTITY);
    expectVec(slerp(IDENTITY, quarter, 1), quarter);
    expectVec(slerp(IDENTITY, quarter, 0.5), axisAngle([0, 0, 1], Math.PI / 4));
    // q and -q are the same rotation: the blend must not go the long way round.
    const same = quarter.map((value) => -value) as typeof quarter;
    expectVec(rotate(slerp(IDENTITY, same, 0.5), [1, 0, 0]), rotate(axisAngle([0, 0, 1], Math.PI / 4), [1, 0, 0]));
    expectVec(slerp(quarter, quarter, 0.3), quarter);
  });

  it("goes part of the way between two points", () => {
    expectVec(lerp([0, 0, 0], [2, 4, -6], 0.25), [0.5, 1, -1.5]);
  });

  it("has a cross product square to both of its inputs", () => {
    const [a, b]: [Vec3, Vec3] = [[1, 2, 3], [-2, 0.5, 4]];
    expect(dot(cross(a, b), a)).toBeCloseTo(0, 9);
    expect(dot(cross(a, b), b)).toBeCloseTo(0, 9);
    expectVec(cross([1, 0, 0], [0, 1, 0]), [0, 0, 1]);
  });
});
