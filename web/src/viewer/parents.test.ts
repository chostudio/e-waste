import { describe, expect, it } from "vitest";
import { type NodeLike, nearestPartAncestor } from "./parents";

const node = (name: string, parent: NodeLike | null = null): NodeLike => ({ name, parent });
const ids = new Map([
  ["arm_node", "arm"],
  ["block_node", "block"],
]);

describe("nearest part ancestor", () => {
  it("is null for a part at the top", () => {
    expect(nearestPartAncestor(node("arm_node"), ids)).toBeNull();
  });

  it("is the direct parent part", () => {
    const arm = node("arm_node");
    expect(nearestPartAncestor(node("block_node", arm), ids)).toBe("arm");
  });

  it("skips a group that is not a part between two parts", () => {
    const arm = node("arm_node");
    const container = node("Group.001", arm);
    expect(nearestPartAncestor(node("block_node", container), ids)).toBe("arm");
  });

  it("is null when no ancestor is a part", () => {
    const scene = node("Scene");
    expect(nearestPartAncestor(node("block_node", node("Group", scene)), ids)).toBeNull();
  });
});
