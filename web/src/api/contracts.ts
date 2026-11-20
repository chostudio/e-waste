// Short names for the parts of the generated contract types (types.ts) that the client uses.
import type { BuildIdeas, ModelManifest, StepGraph } from "./types";

export type {
  BuildIdea,
  BuildIdeas,
  ChosenBuild,
  DetectionResult,
  DisposalHandoff,
  ModelManifest,
  PartsList,
  SafetyReport,
  SourceRef,
  StepGraph,
  UserInventory,
  VerifiedProduct,
} from "./types";

export type Vec3 = [number, number, number];
export type ManifestPart = ModelManifest["parts"][number];
export type ManifestStep = ModelManifest["steps"][number];
export type Anim = ManifestStep["anim"];
export type CameraPreset = ModelManifest["cameras"][string];
export type Attribution = ModelManifest["attribution"][number];
export type GraphStep = StepGraph["steps"][number];
export type RejectedIdea = BuildIdeas["rejected"][number];
export type Extra = BuildIdeas["ideas"][number]["extras"][number];
