import manifestJson from './manifest.json';
import stepGraphJson from './stepGraph.json';
import type { Manifest, Step, StepText } from './types';

const manifest = manifestJson as unknown as Manifest;
const texts = (stepGraphJson as unknown as { steps: StepText[] }).steps;

// Join by position: the manifest lists one entry per step, in StepGraph order.
export const steps: Step[] = texts.map((text, i) => {
  const m = manifest.steps[i];
  return {
    ...text,
    anim: m?.anim ?? { target: text.parts[0], type: 'none' },
    camera: (m && manifest.cameras[m.camera]) ?? null,
  };
});

export const explodeVectors: Record<string, [number, number, number]> = Object.fromEntries(
  manifest.parts.map((p) => [p.node_name, p.explode_vector]),
);

export const productName = '3.5" hard drive to wall clock';
