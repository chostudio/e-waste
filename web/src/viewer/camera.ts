// Camera presets: the manifest's `cameras` hold {position, target} in manifest space (mm, Z up).
import type { CameraPreset, ManifestPart, Vec3 } from "../api/contracts";
import { toScene } from "./coords";
import { add, length, normalize, scale, sub } from "./math";

export const FOV_DEG = 40;

export interface SceneCamera {
  position: Vec3;
  target: Vec3;
}

export function presetToScene(preset: CameraPreset): SceneCamera {
  return { position: toScene(preset.position), target: toScene(preset.target) };
}

/** A front-right-above view (like the manifest's iso_front presets) that frames every part's home box. */
export function overviewCamera(parts: readonly ManifestPart[], fovDeg = FOV_DEG): CameraPreset {
  const min: Vec3 = [Infinity, Infinity, Infinity];
  const max: Vec3 = [-Infinity, -Infinity, -Infinity];
  for (const part of parts) {
    for (let axis = 0; axis < 3; axis++) {
      min[axis] = Math.min(min[axis]!, part.bbox_mm.min[axis]!);
      max[axis] = Math.max(max[axis]!, part.bbox_mm.max[axis]!);
    }
  }
  const target = scale(add(min, max), 0.5);
  const radius = Math.max(1, length(sub(max, min)) / 2);
  const distance = radius / Math.sin(((fovDeg / 2) * Math.PI) / 180);
  const position = add(target, scale(normalize([0.8, -1, 0.9]), distance));
  return { position, target };
}
