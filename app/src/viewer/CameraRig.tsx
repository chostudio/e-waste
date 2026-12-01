import { useFrame, useThree } from '@react-three/fiber';
import { type MutableRefObject, useRef } from 'react';
import * as THREE from 'three';
import { DEFAULT_ORBIT, type Orbit, orbitPosition } from './math';

const wrap = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));

/** Damps the camera toward `goal` every frame; gestures and step presets only ever edit `goal`. */
export function CameraRig({ goal }: { goal: MutableRefObject<Orbit> }) {
  const camera = useThree((s) => s.camera);
  const cur = useRef<Orbit>({ ...DEFAULT_ORBIT, target: DEFAULT_ORBIT.target.clone() });
  const pos = useRef(new THREE.Vector3());

  useFrame((_, dt) => {
    const g = goal.current;
    const c = cur.current;
    const k = 7;
    c.azimuth += wrap(g.azimuth - c.azimuth) * (1 - Math.exp(-k * dt));
    c.polar = THREE.MathUtils.damp(c.polar, g.polar, k, dt);
    c.radius = THREE.MathUtils.damp(c.radius, g.radius, k, dt);
    c.target.set(
      THREE.MathUtils.damp(c.target.x, g.target.x, k, dt),
      THREE.MathUtils.damp(c.target.y, g.target.y, k, dt),
      THREE.MathUtils.damp(c.target.z, g.target.z, k, dt),
    );
    camera.position.copy(orbitPosition(c, pos.current));
    camera.lookAt(c.target);
  });
  return null;
}
