// Which part a part hangs from: the nearest ancestor node that is itself a manifest part. A group in between
// that is not a part (a plain container in the GLB) is skipped.

/** The bit of a node the walk needs; a three.js Object3D fits it. */
export interface NodeLike {
  name: string;
  parent: NodeLike | null;
}

/** The part id of the nearest ancestor of `node` whose name is a part's node name, or null. */
export function nearestPartAncestor(node: NodeLike, idByNode: ReadonlyMap<string, string>): string | null {
  for (let up = node.parent; up; up = up.parent) {
    const id = idByNode.get(up.name);
    if (id) return id;
  }
  return null;
}
