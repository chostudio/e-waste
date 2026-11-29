// Shapes of schemas/step_graph.schema.json and schemas/model_manifest.schema.json (the subset the viewer reads).
export type Vec3 = [number, number, number];

export type AnimType = 'translate' | 'rotate' | 'fade_out' | 'fade_in' | 'none';

export interface StepText {
  id: string;
  n: number;
  phase: 'teardown' | 'build';
  title: string;
  action: string;
  parts: string[];
  tool?: string | null;
  fasteners?: number;
  instruction: string;
  warnings: string[];
  depends_on: string[];
}

export interface StepAnim {
  target: string;
  type: AnimType;
  vector_mm?: Vec3;
  axis?: Vec3;
  angle_deg?: number;
  duration_s?: number;
}

export interface ManifestStep {
  id: string;
  anim: StepAnim;
  camera: string;
}

export interface Manifest {
  parts: { id: string; node_name: string; explode_vector: Vec3 }[];
  steps: ManifestStep[];
  cameras: Record<string, { position: Vec3; target: Vec3 }>;
}

/** One step as the UI uses it: instruction text joined with its animation and camera preset. */
export interface Step extends StepText {
  anim: StepAnim;
  camera: { position: Vec3; target: Vec3 } | null;
}
