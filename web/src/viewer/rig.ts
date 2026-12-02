// Turns the loaded GLB into what the step player drives: one object per manifest part, all at the same level,
// each in its own wrapper group that carries the explode offset. The GLB's node tree (such as head_flex_block
// under head_arm) becomes the `parents` map; the pose model then moves children with their parents, so the
// flattened objects stay simple to place.
import { Color, Group, type Material, type Mesh, type Object3D, Quaternion, type Texture, Vector3 } from "three";
import type { ModelManifest, Vec3 } from "../api/contracts";
import { ACCENT } from "../theme";
import type { SceneHome, SceneTransform } from "./clip";
import { nearestPartAncestor } from "./parents";

export interface RigPart {
  id: string;
  /** A copy of the part's GLB node (without other parts below it), at its world placement. */
  object: Object3D;
  /** Holds `object`; its position is the explode offset. */
  wrapper: Group;
  /** Per-part copies, so ghosting one part leaves the others alone. */
  materials: Material[];
  meshes: Mesh[];
  home: SceneHome;
  /** Size of the part's mesh along its own axes, for choosing a tool's spin axis. */
  extents: Vec3;
}

export interface Rig {
  root: Group;
  parts: Map<string, RigPart>;
  parents: Record<string, string | null>;
  /** Manifest parts with no node in the GLB. */
  missing: string[];
}

const isMesh = (object: Object3D): object is Mesh => (object as Mesh).isMesh === true;

function copyWithout(node: Object3D, skip: (object: Object3D) => boolean): Object3D {
  const copy = node.clone(false);
  for (const child of node.children) if (!skip(child)) copy.add(copyWithout(child, skip));
  return copy;
}

export function buildRig(scene: Object3D, manifest: ModelManifest): Rig {
  scene.updateMatrixWorld(true);
  const idByNode = new Map(manifest.parts.map((part) => [part.node_name, part.id]));
  const nodes = new Map<string, Object3D>();
  scene.traverse((object) => {
    const id = idByNode.get(object.name);
    if (id && !nodes.has(id)) nodes.set(id, object);
  });
  const isPartNode = (object: Object3D) => idByNode.has(object.name);

  const root = new Group();
  root.name = "manual_rig";
  const parts = new Map<string, RigPart>();
  const parents: Record<string, string | null> = {};
  const missing: string[] = [];

  for (const part of manifest.parts) {
    const node = nodes.get(part.id);
    if (!node) {
      missing.push(part.id);
      continue;
    }
    parents[part.id] = nearestPartAncestor(node, idByNode);

    const object = copyWithout(node, isPartNode);
    const position = new Vector3();
    const quaternion = new Quaternion();
    const scale = new Vector3();
    node.matrixWorld.decompose(position, quaternion, scale);
    object.position.copy(position);
    object.quaternion.copy(quaternion);
    object.scale.copy(scale);

    const materials: Material[] = [];
    const meshes: Mesh[] = [];
    object.traverse((child) => {
      if (!isMesh(child)) return;
      meshes.push(child);
      if (Array.isArray(child.material)) {
        child.material = child.material.map((material) => material.clone());
        materials.push(...child.material);
      } else {
        child.material = child.material.clone();
        materials.push(child.material);
      }
    });

    const extents: Vec3 = [0, 0, 0];
    const first = meshes[0];
    if (first) {
      first.geometry.computeBoundingBox();
      const size = first.geometry.boundingBox?.getSize(new Vector3()) ?? new Vector3();
      extents[0] = size.x * Math.abs(scale.x);
      extents[1] = size.y * Math.abs(scale.y);
      extents[2] = size.z * Math.abs(scale.z);
    }

    const wrapper = new Group();
    wrapper.name = `wrapper_${part.id}`;
    wrapper.add(object);
    root.add(wrapper);
    parts.set(part.id, {
      id: part.id,
      object,
      wrapper,
      materials,
      meshes,
      home: { position: [position.x, position.y, position.z], quaternion: [quaternion.x, quaternion.y, quaternion.z, quaternion.w] },
      extents,
    });
  }
  return { root, parts, parents, missing };
}

export function placePart(part: RigPart, transform: SceneTransform): void {
  part.object.position.set(...transform.position);
  part.object.quaternion.set(...transform.quaternion);
}

/** A picture painted on a part (finish.ts: the label's bars, the board's traces) and the part's plain colour. */
export interface Picture {
  map: Texture;
  plain: Color;
}

const WHITE = new Color(1, 1, 1);
type Painted = Material & { map?: Texture | null; color?: Color };

/**
 * A ghost carries no picture, only its plain colour: a label's bars, see-through over the platter in a view
 * from above, read as marks on the platter.
 */
function showPicture(material: Painted, shown: boolean): void {
  const picture = material.userData.picture as Picture | undefined;
  if (!picture || !material.color) return;
  const map = shown ? picture.map : null;
  if (material.map === map) return;
  material.map = map;
  material.color.copy(shown ? WHITE : picture.plain);
  material.needsUpdate = true;
}

/**
 * Ghosting and fades. A see-through part writes no depth and draws after solid ones, which keeps the solid
 * parts behind it visible. `fading` keeps the part transparent and visible while a fade track runs.
 */
export function setPartOpacity(part: RigPart, opacity: number, fading = false): void {
  const transparent = fading || opacity < 1;
  for (const material of part.materials) {
    showPicture(material, fading || opacity >= 1);
    material.opacity = opacity;
    if (material.transparent !== transparent) {
      material.transparent = transparent;
      material.needsUpdate = true;
    }
    material.depthWrite = !transparent;
  }
  for (const mesh of part.meshes) mesh.renderOrder = transparent ? 1 : 0;
  part.object.visible = fading || opacity > 0;
}

export function disposeRig(rig: Rig): void {
  // Geometry belongs to the loader's cache; only the per-part material copies are ours.
  for (const part of rig.parts.values()) for (const material of part.materials) material.dispose();
}

const GLOW = new Color(ACCENT);
// A hint of the outline's colour only: the outline is what marks the part. A stronger tint paints over the
// part's own finish, turns steel yellow, and the platter, the part most steps are about, stops
// being a mirror.
const GLOW_STRENGTH = 0.03;
/** The part a step is about also mirrors the studio a little more than its neighbours: lit, not painted. */
const GLOW_REFLECTION = 1.2;
type Lit = Material & { emissive?: Color; emissiveIntensity?: number; envMapIntensity?: number };
const unlit = new WeakMap<Material, { colour: Color; strength: number; reflection: number }>();

/** Mark the part the current step is about, so it stands out from parts of the same metal around it. */
export function setPartGlow(part: RigPart, on: boolean): void {
  for (const material of part.materials as Lit[]) {
    if (!material.emissive) continue;
    if (!unlit.has(material)) {
      unlit.set(material, {
        colour: material.emissive.clone(),
        strength: material.emissiveIntensity ?? 1,
        reflection: material.envMapIntensity ?? 1,
      });
    }
    const rest = unlit.get(material)!;
    if (material.envMapIntensity !== undefined) material.envMapIntensity = rest.reflection * (on ? GLOW_REFLECTION : 1);
    // A picture keeps its own colours: the tint would turn a label's grey bars brown.
    const tinted = on && !material.userData.picture;
    material.emissive.copy(tinted ? GLOW : rest.colour);
    material.emissiveIntensity = tinted ? GLOW_STRENGTH : rest.strength;
  }
}
