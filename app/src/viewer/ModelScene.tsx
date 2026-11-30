import { useFrame, useLoader } from '@react-three/fiber';
import { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { type GLTF, GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { explodeVectors, steps } from '../data/demo';
import { colors } from '../theme';
import { EXPLODE_METRES, poseAt, toYup } from './math';

// eslint-disable-next-line @typescript-eslint/no-require-imports
const MODEL = require('../../assets/models/hdd.glb');
const HIGHLIGHT = new THREE.Color(colors.accent);

export interface Playback {
  step: number;
  startedAt: number; // clock seconds; NaN = start on the next frame
  explode: number; // 0..1
}

function Part({ node, playback }: { node: THREE.Mesh; playback: { current: Playback } }) {
  const ref = useRef<THREE.Mesh>(null);
  const home = useMemo(() => node.position.clone(), [node]);
  const material = useMemo(() => {
    const m = (node.material as THREE.MeshStandardMaterial).clone();
    // No environment map is baked, so strongly metallic parts would render near black; keep them readable.
    m.metalness = Math.min(m.metalness ?? 0, 0.35);
    m.transparent = true;
    return m;
  }, [node]);
  useEffect(() => () => material.dispose(), [material]);

  useFrame(({ clock }) => {
    const mesh = ref.current;
    if (!mesh) return;
    const pb = playback.current;
    if (Number.isNaN(pb.startedAt)) pb.startedAt = clock.elapsedTime;
    const dur = steps[pb.step]?.anim.duration_s ?? 2;
    const pose = poseAt(node.name, steps, pb.step, (clock.elapsedTime - pb.startedAt) / dur);
    const explode = explodeVectors[node.name] ?? [0, 0, 0];
    mesh.position.copy(home).add(pose.position).add(toYup(explode, 1).multiplyScalar(EXPLODE_METRES * pb.explode));
    mesh.quaternion.copy(pose.quaternion);
    // Earlier-step parts fade back so the part being worked on stands out.
    const opacity = pose.opacity * (pose.touched ? 0.3 : 1);
    material.opacity = opacity;
    material.depthWrite = opacity > 0.95;
    mesh.visible = opacity > 0.01;
    mesh.renderOrder = opacity > 0.95 ? 0 : 1;
    const pulse = pose.moving ? 0.25 + 0.15 * Math.sin(clock.elapsedTime * 6) : 0;
    material.emissive.copy(HIGHLIGHT).multiplyScalar(pulse);
  });

  return <mesh ref={ref} name={node.name} geometry={node.geometry} material={material} position={home} rotation={node.rotation} scale={node.scale} />;
}

export function ModelScene({ playback, onBounds }: { playback: { current: Playback }; onBounds: (box: THREE.Box3) => void }) {
  const gltf = useLoader(GLTFLoader, MODEL) as GLTF;
  const group = useRef<THREE.Group>(null);
  const meshes = useMemo(() => {
    const out: THREE.Mesh[] = [];
    gltf.scene.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) out.push(o as THREE.Mesh);
    });
    return out;
  }, [gltf]);

  useEffect(() => {
    onBounds(new THREE.Box3().setFromObject(gltf.scene));
  }, [gltf, onBounds]);

  return (
    <group ref={group}>
      {meshes.map((m) => (
        <Part key={m.uuid} node={m} playback={playback} />
      ))}
    </group>
  );
}
