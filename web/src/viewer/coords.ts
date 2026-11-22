// The manifest speaks millimetres with Z up (Blender's scene axes); the GLB, after glTF export, is metres with
// Y up. Blender's exporter maps (x, y, z) to (x, z, -y). Every manifest vector goes through here before it
// touches the three.js scene.
import type { Vec3 } from "../api/contracts";
import type { Quat } from "./math";

export const METRES_PER_MM = 0.001;

/** A point or offset in manifest space (mm, Z up) as scene space (m, Y up). */
export function toScene(v: Vec3): Vec3 {
  return [v[0] * METRES_PER_MM, v[2] * METRES_PER_MM, -v[1] * METRES_PER_MM];
}

/** A direction (no scaling) in manifest axes as scene axes. */
export function directionToScene(v: Vec3): Vec3 {
  return [v[0], v[2], -v[1]];
}

/** A rotation in manifest axes as the same rotation in scene axes: the axis changes basis, the angle stays. */
export function quatToScene(q: Quat): Quat {
  return [q[0], q[2], -q[1], q[3]];
}

/** A point in scene space (m, Y up) as manifest space (mm, Z up): the way back from toScene. */
export function fromScene(v: Vec3): Vec3 {
  return [v[0] / METRES_PER_MM, -v[2] / METRES_PER_MM, v[1] / METRES_PER_MM];
}
