import { useMemo } from 'react';
import * as THREE from 'three';
import { colors } from '../theme';

function lines(points: number[]) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(points, 3));
  return g;
}

/** Floor grid and axes, plus the ruler line geometry built by rulers.ts (labels are drawn by the overlay). */
export function Guides({ box, grid, rulerGeos }: { box: THREE.Box3 | null; grid: boolean; rulerGeos: THREE.BufferGeometry[] | null }) {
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
      {rulerGeos?.map((g, i) => (
        <lineSegments key={i} geometry={g}>
          <lineBasicMaterial color="#F2F4F8" />
        </lineSegments>
      ))}
    </>
  );
}
