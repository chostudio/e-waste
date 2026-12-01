import { useFrame, useLoader } from '@react-three/fiber';
import { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { type GLTF, GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { explodeVectors, steps } from '../data/demo';
import { colors } from '../theme';
import { EXPLODE_METRES, type PartPose, poseAt, toYup } from './math';

// eslint-disable-next-line @typescript-eslint/no-require-imports
const MODEL = require('../../assets/models/hdd.glb');
const HIGHLIGHT = new THREE.Color(colors.accent);
// The scene's tool models (docs/kiro-inputs/modeler.md, "Tools"). This viewer plays no tool animation, so they stay hidden.
const TOOLS = new Set(['torx_screwdriver', 'spudger']);
// What the user adds for the build (the clock kit) has an id that starts with inv_. It lies beside the device from
// the start, so during the teardown it is shown faintly, as the web client shows it.
const isExtra = (name: string) => name.startsWith('inv_');
const EXTRA_OPACITY_IN_TEARDOWN = 0.12;
const TOUCHED_OPACITY = 0.3;

export interface Playback {
  step: number;
  startedAt: number; // clock seconds; NaN = start on the next frame
  explode: number; // 0..1
}

/** One manifest part: its node in the model, where that node rests, and the meshes it draws itself. */
interface Part {
  name: string;
  node: THREE.Object3D;
  parent: Part | null; // the nearest part above it in the model, which carries it along
  home: THREE.Vector3;
  homeQuaternion: THREE.Quaternion;
  restParentWorld: THREE.Quaternion; // world rotation of the node's parent at rest, used when `parent` is null
  world: THREE.Quaternion; // this frame's world rotation, for its children
  materials: THREE.MeshStandardMaterial[];
  meshes: THREE.Mesh[];
  pose: PartPose | null;
}

interface Rest {
  position: THREE.Vector3;
  quaternion: THREE.Quaternion;
}

/**
 * The model's parts, parents before children, and the box around the device at rest.
 *
 * The baked model parents some parts to others (the lid's screws and label to the lid, the walls to the base), so
 * the scene graph is kept and each part node is moved in place: a child then follows its parent. useLoader caches
 * the scene and this component moves its nodes, so every node's rest pose is kept on the node and put back first.
 */
function readParts(scene: THREE.Object3D): { parts: Part[]; deviceBox: THREE.Box3 } {
  scene.traverse((o) => {
    const rest = o.userData.rest as Rest | undefined;
    if (rest) {
      o.position.copy(rest.position);
      o.quaternion.copy(rest.quaternion);
    } else {
      o.userData.rest = { position: o.position.clone(), quaternion: o.quaternion.clone() } satisfies Rest;
    }
  });
  scene.updateMatrixWorld(true);

  const parts: Part[] = [];
  const byNode = new Map<THREE.Object3D, Part>();
  // traverse visits a parent before its children, so `parts` comes out parents first.
  scene.traverse((o) => {
    if (!(o.name in explodeVectors)) return;
    let above = o.parent;
    while (above && !byNode.has(above)) above = above.parent;
    const part: Part = {
      name: o.name,
      node: o,
      parent: above ? (byNode.get(above) ?? null) : null,
      home: o.position.clone(),
      homeQuaternion: o.quaternion.clone(),
      restParentWorld: o.parent ? o.parent.getWorldQuaternion(new THREE.Quaternion()) : new THREE.Quaternion(),
      world: new THREE.Quaternion(),
      materials: [],
      meshes: [],
      pose: null,
    };
    byNode.set(o, part);
    parts.push(part);
  });

  // A mesh belongs to the nearest part at or above it; a mesh under no part is drawn as the file has it.
  scene.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    let owner: THREE.Object3D | null = mesh;
    while (owner && !byNode.has(owner)) owner = owner.parent;
    const part = owner && byNode.get(owner);
    if (!part) return;
    const source = (mesh.userData.sourceMaterial ?? mesh.material) as THREE.MeshStandardMaterial;
    mesh.userData.sourceMaterial = source;
    const material = source.clone();
    // No environment map is baked, so strongly metallic parts would render near black; keep them readable.
    material.metalness = Math.min(material.metalness ?? 0, 0.35);
    material.transparent = true;
    mesh.material = material;
    part.materials.push(material);
    part.meshes.push(mesh);
  });

  // The rulers and the size readout describe the device: the tools and the build's extras lie beside it.
  const deviceBox = new THREE.Box3();
  for (const part of parts) {
    if (!part.parent && !TOOLS.has(part.name) && !isExtra(part.name)) deviceBox.expandByObject(part.node);
  }
  if (deviceBox.isEmpty()) deviceBox.setFromObject(scene);
  return { parts, deviceBox };
}

export function ModelScene({ playback, onBounds }: { playback: { current: Playback }; onBounds: (box: THREE.Box3) => void }) {
  const gltf = useLoader(GLTFLoader, MODEL) as GLTF;
  const { parts, deviceBox } = useMemo(() => readParts(gltf.scene), [gltf]);
  const scratch = useMemo(() => ({ offset: new THREE.Vector3(), inverse: new THREE.Quaternion() }), []);

  useEffect(() => {
    onBounds(deviceBox);
  }, [deviceBox, onBounds]);

  useEffect(
    () => () => {
      for (const part of parts) for (const material of part.materials) material.dispose();
    },
    [parts],
  );

  useFrame(({ clock }) => {
    const pb = playback.current;
    if (Number.isNaN(pb.startedAt)) pb.startedAt = clock.elapsedTime;
    const dur = steps[pb.step]?.anim.duration_s ?? 2;
    const progress = (clock.elapsedTime - pb.startedAt) / dur;
    const teardown = steps[pb.step]?.phase === 'teardown';

    for (const part of parts) {
      const pose = poseAt(part.name, steps, pb.step, progress);
      part.pose = pose;

      // A step's vector and a part's explode vector are in the world's frame; the node moves in its parent's.
      const parentWorld = part.parent ? part.parent.world : part.restParentWorld;
      const inverse = scratch.inverse.copy(parentWorld).invert();
      const explode = explodeVectors[part.name] ?? [0, 0, 0];
      const offset = scratch.offset.copy(toYup(explode, 1)).multiplyScalar(EXPLODE_METRES * pb.explode).add(pose.position);
      part.node.position.copy(part.home).add(offset.applyQuaternion(inverse));
      // The step turns the part about its own origin, on top of the rotation it rests in.
      part.node.quaternion.copy(inverse).multiply(pose.quaternion).multiply(parentWorld).multiply(part.homeQuaternion);
      part.world.copy(parentWorld).multiply(part.node.quaternion);

      // What happened to a part also shows on the parts it carries: the lid's screws fade with the lid.
      let opacity = 1;
      let touched = false;
      let moving = false;
      for (let each: Part | null = part; each; each = each.parent) {
        if (!each.pose) continue;
        opacity *= each.pose.opacity;
        touched ||= each.pose.touched;
        moving ||= each.pose.moving;
      }
      // Earlier-step parts fade back so the part being worked on stands out.
      if (touched) opacity *= TOUCHED_OPACITY;
      if (teardown && isExtra(part.name)) opacity = Math.min(opacity, EXTRA_OPACITY_IN_TEARDOWN);
      const shown = !TOOLS.has(part.name) && opacity > 0.01;
      const pulse = moving ? 0.25 + 0.15 * Math.sin(clock.elapsedTime * 6) : 0;
      for (const material of part.materials) {
        material.opacity = opacity;
        material.depthWrite = opacity > 0.95;
        material.emissive.copy(HIGHLIGHT).multiplyScalar(pulse);
      }
      for (const mesh of part.meshes) {
        mesh.visible = shown;
        mesh.renderOrder = opacity > 0.95 ? 0 : 1;
      }
    }
  });

  return <primitive object={gltf.scene} />;
}
