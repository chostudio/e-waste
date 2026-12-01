/// <reference types="node" />
// Test data: the real baked demo model and the example chain, read from the repository (outside web/).
import { readFileSync } from "node:fs";
import type {
  BuildIdeas,
  ChosenBuild,
  DetectionResult,
  ModelManifest,
  PartsList,
  SafetyReport,
  StepGraph,
  UserInventory,
  Vec3,
  VerifiedProduct,
} from "../api/contracts";
import type { RecordedInput, StatusDocument } from "../api/status";
import type { ScenePlan } from "../api/types";
import { add, multiply, type Quat, rotate } from "../viewer/math";
import { type NodeLike, nearestPartAncestor } from "../viewer/parents";

const repo = new URL("../../../", import.meta.url);

export function readRepo(path: string): Buffer {
  return readFileSync(new URL(path, repo));
}

export function readJson<T>(path: string): T {
  return JSON.parse(readRepo(path).toString("utf8")) as T;
}

const example = <T>(name: string) => readJson<T>(`schemas/examples/hdd_demo/${name}.json`);

export const demoManifest = () => readJson<ModelManifest>("fixtures/demo/model/manifest.json");
export const exampleManifest = () => example<ModelManifest>("model_manifest");
export const stepGraph = () => example<StepGraph>("step_graph");
export const scenePlan = () => example<ScenePlan>("scene_plan");
export const buildIdeas = () => example<BuildIdeas>("build_ideas");
export const recordedInputs = () => readJson<RecordedInput[]>("fixtures/demo/inputs.json");

export interface GlbNode {
  name: string;
  parent: string | null;
  /** World translation and rotation, metres, Y up. */
  translation: Vec3;
  rotation: Quat;
}

/** The node tree of a GLB file in the repository. */
export function glbNodes(path: string): Map<string, GlbNode> {
  return parseGlbNodes(readRepo(path));
}

/** The node tree of a GLB, read from its JSON chunk: no three.js loader needed. */
export function parseGlbNodes(bytes: Buffer): Map<string, GlbNode> {
  const jsonLength = bytes.readUInt32LE(12);
  const gltf = JSON.parse(bytes.subarray(20, 20 + jsonLength).toString("utf8")) as {
    nodes: { name: string; translation?: Vec3; rotation?: Quat; children?: number[] }[];
    scenes: { nodes: number[] }[];
  };
  const out = new Map<string, GlbNode>();
  const visit = (index: number, parent: GlbNode | null) => {
    const node = gltf.nodes[index]!;
    const local = node.translation ?? [0, 0, 0];
    const localRotation = node.rotation ?? [0, 0, 0, 1];
    const world: GlbNode = parent
      ? {
          name: node.name,
          parent: parent.name,
          translation: add(parent.translation, rotate(parent.rotation, local)),
          rotation: multiply(parent.rotation, localRotation),
        }
      : { name: node.name, parent: null, translation: local, rotation: localRotation };
    out.set(node.name, world);
    for (const child of node.children ?? []) visit(child, world);
  };
  for (const index of gltf.scenes[0]!.nodes) visit(index, null);
  return out;
}

/** Part parents as the viewer reads them: the production walk over the GLB node tree, keyed by part id. */
export function glbParents(manifest: ModelManifest = demoManifest()): Record<string, string | null> {
  const nodes = glbNodes("fixtures/demo/model/model.glb");
  const idByNode = new Map(manifest.parts.map((part) => [part.node_name, part.id]));
  const asNodeLike = (name: string): NodeLike => {
    const parent = nodes.get(name)?.parent;
    return {
      name,
      get parent() {
        return parent ? asNodeLike(parent) : null;
      },
    };
  };
  const parents: Record<string, string | null> = {};
  for (const part of manifest.parts) {
    if (nodes.has(part.node_name)) parents[part.id] = nearestPartAncestor(asNodeLike(part.node_name), idByNode);
  }
  return parents;
}

/** A status document as the API would send it, built from the example chain. */
export function statusDoc(status: StatusDocument["status"], artifacts: (keyof typeof ARTIFACTS)[]): StatusDocument {
  const stored: StatusDocument["artifacts"] = {};
  for (const kind of artifacts) Object.assign(stored, { [kind]: { version: 1, payload: ARTIFACTS[kind]() } });
  return {
    id: "00000000-0000-4000-8000-000000000000",
    status,
    replay: true,
    created_at: "2026-11-20T00:00:00+00:00",
    updated_at: "2026-11-20T00:00:00+00:00",
    stages: [],
    artifacts: stored,
    recorded_inputs: recordedInputs(),
  };
}

const ARTIFACTS = {
  detection_result: () => example<DetectionResult>("detection_result"),
  verified_product: () => example<VerifiedProduct>("verified_product"),
  parts_list: () => example<PartsList>("parts_list"),
  safety_report: () => example<SafetyReport>("safety_report"),
  user_inventory: () => example<UserInventory>("user_inventory"),
  build_ideas: () => example<BuildIdeas>("build_ideas"),
  chosen_build: () => example<ChosenBuild>("chosen_build"),
  step_graph: () => example<StepGraph>("step_graph"),
};
