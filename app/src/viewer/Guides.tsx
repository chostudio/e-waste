import { useMemo } from 'react';
import * as THREE from 'three';
import { colors } from '../theme';

const MM = 0.001;

function lines(points: number[]) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(points, 3));
  return g;
}

/** Ruler along one axis: a base line plus a tick every 10 mm, longer every 50 mm. */
function ruler(origin: THREE.Vector3, axis: 'x' | 'y' | 'z', lengthM: number, tickDir: THREE.Vector3) {
  const pts: number[] = [];
  const dir = new THREE.Vector3(axis === 'x' ? 1 : 0, axis === 'y' ? 1 : 0, axis === 'z' ? 1 : 0);
  const end = origin.clone().addScaledVector(dir, lengthM);
  pts.push(...origin.toArray(), ...end.toArray());
  const total = Math.floor(lengthM / MM + 1e-6);
  for (let mm = 0; mm <= total; mm += 10) {
    const p = origin.clone().addScaledVector(dir, mm * MM);
    const len = (mm % 50 === 0 ? 6 : 3) * MM;
    pts.push(...p.toArray(), ...p.clone().addScaledVector(tickDir, len).toArray());
  }
  // closing tick at the true end of the dimension
  pts.push(...end.toArray(), ...end.clone().addScaledVector(tickDir, 6 * MM).toArray());
  return lines(pts);
}

export function Guides({ box, grid, rulers }: { box: THREE.Box3 | null; grid: boolean; rulers: boolean }) {
  const floor = (box?.min.y ?? 0) - 0.003;

  const axes = useMemo(() => {
    const L = 0.06;
    const o = new THREE.Vector3(0, floor, 0);
    return [
      { color: '#FF6B6B', geo: lines([...o.toArray(), o.x + L, o.y, o.z]) }, // X
      { color: '#4ADE80', geo: lines([...o.toArray(), o.x, o.y, o.z - L]) }, // Y (Blender), scene -Z
      { color: '#60A5FA', geo: lines([...o.toArray(), o.x, o.y + L, o.z]) }, // Z (Blender up), scene +Y
    ];
  }, [floor]);

  const rulerGeos = useMemo(() => {
    if (!box) return [];
    const gap = 12 * MM;
    const w = box.max.x - box.min.x;
    const h = box.max.y - box.min.y;
    const d = box.max.z - box.min.z;
    return [
      ruler(new THREE.Vector3(box.min.x, box.min.y, box.max.z + gap), 'x', w, new THREE.Vector3(0, 0, 1)),
      ruler(new THREE.Vector3(box.max.x + gap, box.min.y, box.min.z), 'z', d, new THREE.Vector3(1, 0, 0)),
      ruler(new THREE.Vector3(box.min.x - gap, box.min.y, box.max.z + gap), 'y', h, new THREE.Vector3(-1, 0, 0)),
    ];
  }, [box]);

  return (
    <>
      {grid && (
        <>
          <gridHelper args={[0.4, 40, colors.viewerGridStrong, colors.viewerGrid]} position={[0, floor, 0]} />
          {axes.map((a) => (
            <lineSegments key={a.color} geometry={a.geo}>
              <lineBasicMaterial color={a.color} />
            </lineSegments>
          ))}
        </>
      )}
      {rulers &&
        rulerGeos.map((g, i) => (
          <lineSegments key={i} geometry={g}>
            <lineBasicMaterial color="#F2F4F8" />
          </lineSegments>
        ))}
    </>
  );
}
