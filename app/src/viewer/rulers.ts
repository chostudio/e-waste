import * as THREE from 'three';

export type Units = 'metric' | 'imperial';

export interface Anchor {
  key: string;
  text: string;
  pos: THREE.Vector3;
  strong?: boolean; // the total length at the end of a ruler
}

const MM = 0.001;
const INCH_MM = 25.4;

export function formatLength(mm: number, units: Units) {
  return units === 'metric' ? `${Math.round(mm)} mm` : `${(mm / INCH_MM).toFixed(2)} in`;
}

function lines(points: number[]) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(points, 3));
  return g;
}

/**
 * One ruler along an axis. Metric ticks every 10 mm (long every 50 mm, labelled in mm);
 * imperial ticks every 1/4 in (long every inch, labelled in inches). The end carries the total with its unit.
 */
function ruler(key: string, origin: THREE.Vector3, axis: 'x' | 'y' | 'z', lengthM: number, tickDir: THREE.Vector3, units: Units) {
  const dir = new THREE.Vector3(axis === 'x' ? 1 : 0, axis === 'y' ? 1 : 0, axis === 'z' ? 1 : 0);
  const minorM = (units === 'metric' ? 10 : INCH_MM / 4) * MM;
  const majorEvery = units === 'metric' ? 5 : 4;
  const end = origin.clone().addScaledVector(dir, lengthM);
  const pts: number[] = [...origin.toArray(), ...end.toArray()];
  const anchors: Anchor[] = [];
  const count = Math.floor(lengthM / minorM + 1e-6);

  for (let i = 0; i <= count; i++) {
    const major = i % majorEvery === 0;
    const p = origin.clone().addScaledVector(dir, i * minorM);
    pts.push(...p.toArray(), ...p.clone().addScaledVector(tickDir, (major ? 6 : 3) * MM).toArray());
    const farFromEnd = lengthM - i * minorM > minorM * majorEvery * 0.6;
    if (major && i > 0 && farFromEnd) {
      const n = units === 'metric' ? i * 10 : i / 4;
      anchors.push({ key: `${key}-${i}`, text: String(n), pos: p.clone().addScaledVector(tickDir, 10 * MM) });
    }
  }
  pts.push(...end.toArray(), ...end.clone().addScaledVector(tickDir, 6 * MM).toArray());
  anchors.push({
    key: `${key}-end`,
    text: formatLength(lengthM / MM, units),
    pos: end.clone().addScaledVector(tickDir, 14 * MM),
    strong: true,
  });
  return { geo: lines(pts), anchors };
}

export function buildRulers(box: THREE.Box3, units: Units) {
  const gap = 12 * MM;
  const w = box.max.x - box.min.x;
  const h = box.max.y - box.min.y;
  const d = box.max.z - box.min.z;
  const all = [
    ruler('w', new THREE.Vector3(box.min.x, box.min.y, box.max.z + gap), 'x', w, new THREE.Vector3(0, 0, 1), units),
    ruler('d', new THREE.Vector3(box.max.x + gap, box.min.y, box.min.z), 'z', d, new THREE.Vector3(1, 0, 0), units),
    ruler('h', new THREE.Vector3(box.min.x - gap, box.min.y, box.max.z + gap), 'y', h, new THREE.Vector3(-1, 0, 0), units),
  ];
  return { geos: all.map((r) => r.geo), anchors: all.flatMap((r) => r.anchors) };
}
