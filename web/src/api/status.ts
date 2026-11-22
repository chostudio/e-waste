// The job status document of GET /api/jobs/{id} (backend/README.md, "The status document"). It is not a
// schema in schemas/, so its type is written here by hand; each artifact payload uses the generated types.
import type {
  BuildIdeas,
  ChosenBuild,
  DetectionResult,
  DisposalHandoff,
  ModelManifest,
  PartsList,
  SafetyReport,
  StepGraph,
  UserInventory,
  VerifiedProduct,
} from "./contracts";
import type { ScenePlan } from "./types";

export type JobStatus =
  | "uploaded"
  | "extracting_frames"
  | "detecting"
  | "researching"
  | "awaiting_product_confirm"
  | "tearing_down"
  | "safety_review"
  | "ideating"
  | "awaiting_build_choice"
  | "writing_manual"
  | "modeling"
  | "ready"
  | "blocked"
  | "failed";

export interface StageStatus {
  name: string;
  status: "pending" | "running" | "done" | "failed";
  /** True when the stage stored a hand-written recorded output instead of running. */
  standin?: boolean;
  started_at?: string;
  finished_at?: string;
}

export interface Stored<T> {
  version: number;
  payload: T;
}

export interface Artifacts {
  detection_result?: Stored<DetectionResult>;
  verified_product?: Stored<VerifiedProduct>;
  parts_list?: Stored<PartsList>;
  safety_report?: Stored<SafetyReport>;
  disposal_handoff?: Stored<DisposalHandoff>;
  user_inventory?: Stored<UserInventory>;
  build_ideas?: Stored<BuildIdeas>;
  chosen_build?: Stored<ChosenBuild>;
  step_graph?: Stored<StepGraph>;
  scene_plan?: Stored<ScenePlan>;
  model_manifest?: Stored<ModelManifest>;
}

export interface TemplateMatch {
  candidate_index: number;
  category: string;
  match: "unique" | "tie" | "none";
  template_category: string | null;
  options: { category: string; label: string }[];
}

export interface RecordedInput {
  endpoint: string;
  body: Record<string, unknown>;
}

export interface StatusDocument {
  id: string;
  status: JobStatus;
  replay: boolean;
  created_at: string;
  updated_at: string;
  /** All nine stages, in pipeline order. */
  stages: StageStatus[];
  artifacts: Artifacts;
  /** Only at awaiting_product_confirm. */
  template_matches?: TemplateMatch[];
  /** Only when failed. */
  error?: string;
  /** Only on a demo job: the pause inputs to post, in order. */
  recorded_inputs?: RecordedInput[];
  /**
   * On a job with a model manifest: manifest *_key value -> URL. The demo's files come from the API itself; a
   * stored model's are presigned storage URLs, which stop working after about an hour.
   */
  files?: Record<string, string>;
}

export const STAGE_LABELS: Record<string, string> = {
  media: "Read the video",
  detector: "Identify the device",
  researcher: "Check the product",
  teardown: "Find how it comes apart",
  safety: "Safety check",
  ideator: "Suggest builds",
  manual: "Write the manual",
  modeler: "Plan the 3D model",
  bpy_worker: "Build the 3D model",
};

export const STATUS_LABELS: Record<JobStatus, string> = {
  uploaded: "Uploaded",
  extracting_frames: "Reading the video",
  detecting: "Identifying the device",
  researching: "Checking the product",
  awaiting_product_confirm: "Waiting for you to confirm the product",
  tearing_down: "Finding how it comes apart",
  safety_review: "Running the safety check",
  ideating: "Suggesting builds",
  awaiting_build_choice: "Waiting for you to choose a build",
  writing_manual: "Writing the manual",
  modeling: "Building the 3D model",
  ready: "Manual ready",
  blocked: "Stopped for safety",
  failed: "Failed",
};
