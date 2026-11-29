import * as THREE from 'three';
import type { Step, Vec3 } from '../data/types';

// Manifest vectors are millimetres in Blender's Z-up frame; glTF scenes are metres, Y-up.
export const MM = 0.001;
export const EXPLODE_METRES = 0.08;

export const toYup = (v: Vec3, scale = MM) => new THREE.Vector3(v[0], v[2], -v[1]).multiplyScalar(scale);

export const ease = (t: number) => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);

export interface PartPose {
  position: THREE.Vector3;
  quaternion: THREE.Quaternion;
  opacity: number; // 0..1, before the "earlier parts are ghosted" rule
  moving: boolean;
  touched: boolean; // an earlier step already moved this part
}

/**
 * Pose of `partId` while step `k` plays at progress `t` (0..1): steps before k are held at their end pose,
 * step k is interpolated. Steps after k have not happened yet.
 */
export function poseAt(partId: string, steps: Step[], k: number, t: number): PartPose {
  const position = new THREE.Vector3();
  const quaternion = new THREE.Quaternion();
  let opacity = 1;
  let moving = false;
  let touched = false;
  // A part introduced by fade_in is hidden until its step.
  const intro = steps.findIndex((s) => s.anim.target === partId && s.anim.type === 'fade_in');
  if (intro > k) opacity = 0;

  steps.forEach((s, i) => {
    if (s.anim.target !== partId || i > k) return;
    const p = i < k ? 1 : ease(Math.min(1, Math.max(0, t)));
    if (i < k) touched = true;
    if (i === k) moving = s.anim.type !== 'none' && p < 1;
    switch (s.anim.type) {
      case 'translate':
        if (s.anim.vector_mm) position.add(toYup(s.anim.vector_mm).multiplyScalar(p));
        break;
      case 'rotate': {
        const axis = toYup(s.anim.axis ?? [0, 0, 1], 1).normalize();
        const q = new THREE.Quaternion().setFromAxisAngle(axis, THREE.MathUtils.degToRad(s.anim.angle_deg ?? 0) * p);
        quaternion.premultiply(q);
        break;
      }
      case 'fade_in':
        opacity = p;
        break;
      case 'fade_out':
        opacity = 1 - p;
        break;
      default:
        break;
    }
  });
  return { position, quaternion, opacity, moving, touched };
}

/** Eased camera move target as spherical coordinates around a look-at point. */
export interface Orbit {
  azimuth: number;
  polar: number; // 0 = straight down onto the model
  radius: number;
  target: THREE.Vector3;
}

export const RADIUS_MIN = 0.07;
export const RADIUS_MAX = 0.55;
export const POLAR_MIN = 0.05;
export const POLAR_MAX = Math.PI - 0.05;

export const clampOrbit = (o: Orbit): Orbit => ({
  ...o,
  polar: THREE.MathUtils.clamp(o.polar, POLAR_MIN, POLAR_MAX),
  radius: THREE.MathUtils.clamp(o.radius, RADIUS_MIN, RADIUS_MAX),
});

export function orbitFromLookAt(position: Vec3, target: Vec3): Orbit {
  const p = toYup(position);
  const t = toYup(target);
  const d = p.clone().sub(t);
  const radius = d.length();
  return clampOrbit({
    azimuth: Math.atan2(d.x, d.z),
    polar: Math.acos(THREE.MathUtils.clamp(d.y / radius, -1, 1)),
    radius,
    target: t,
  });
}

export function orbitPosition(o: Orbit, out = new THREE.Vector3()) {
  const s = Math.sin(o.polar);
  return out.set(s * Math.sin(o.azimuth), Math.cos(o.polar), s * Math.cos(o.azimuth)).multiplyScalar(o.radius).add(o.target);
}

export const DEFAULT_ORBIT: Orbit = orbitFromLookAt([150, -190, 165], [0, 0, 15]);
