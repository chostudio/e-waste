// Builds the three.js clip for one manual step at runtime (web-client requirement 7). The bpy worker exports no
// clips; the step's `anim` says what moves, and the clip is sampled from the pose model so cumulative moves,
// parents and rotation pivots all come out right:
//   translate -> VectorKeyframeTrack on .position, rotate -> QuaternionKeyframeTrack on .quaternion,
//   fade_in / fade_out -> one NumberKeyframeTrack on .material.opacity per mesh of the part, none -> no track for the part.
// A tool animation adds a QuaternionKeyframeTrack on the tool part for the same duration.
import { AnimationClip, type KeyframeTrack, NumberKeyframeTrack, QuaternionKeyframeTrack, VectorKeyframeTrack } from "three";
import type { Vec3 } from "../api/contracts";
import { quatToScene, toScene } from "./coords";
import { add, axisAngle, lerp, multiply, type Quat, rotate, slerp, sub, ZERO } from "./math";
import { applyStep, easeInOut, type Model, poseAfter, type Rigid, subtree } from "./pose";
import { type ToolAnim, toolAngle } from "./tools";

export const DEFAULT_DURATION_S = 2;
export const SAMPLES_PER_SECOND = 30;

/** A part's placement in the loaded scene before any step (m, Y up), read from the GLB. */
export interface SceneHome {
  position: Vec3;
  quaternion: Quat;
}

export interface SceneTransform {
  position: Vec3;
  quaternion: Quat;
}

/** Where a part with home placement `home` sits after the manifest-space motion `rigid`. */
export function sceneTransform(home: SceneHome, rigid: Rigid): SceneTransform {
  const q = quatToScene(rigid.q);
  return { position: add(rotate(q, home.position), toScene(rigid.t)), quaternion: multiply(q, home.quaternion) };
}

export interface ToolPlay {
  partId: string;
  anim: ToolAnim;
  /** Unit axis in the tool's own frame (see toolAxis). */
  axisLocal: Vec3;
  /**
   * Where the tool works on the part (see toolWork). Without it the tool plays where it rests. `tip` is the
   * tool's tip in its own frame: a tool that rocks turns about it, so the tip stays where it was put.
   */
  work?: SceneTransform & { tip?: Vec3 };
}

/** How long a tool takes to reach the part, work on it and return, before the part itself moves. */
export const TOOL_TIME_S = 2.2;
/** The share of that time the tool spends on the way there, and again on the way back. */
export const TOOL_TRAVEL = 0.22;

/**
 * How far a tool is from its rest place `time` seconds into a step whose tool takes `lead` seconds: 0 at rest,
 * 1 at the part, eased on the way there and back. 0 once the tool's time is over, and for a step without any.
 */
export function toolAway(time: number, lead: number): number {
  if (lead <= 0 || time <= 0 || time >= lead) return 0;
  const share = time / lead;
  const raw = Math.min(share, 1 - share) / TOOL_TRAVEL;
  return raw >= 1 ? 1 : easeInOut(raw);
}

export interface ClipInput {
  model: Model;
  index: number;
  homes: Record<string, SceneHome>;
  /** The track name's node part for a part id, e.g. the object's uuid. */
  nodeName: (partId: string) => string;
  /** The track name's node for each mesh of a part (the part's node itself may be a group): fades bind here. */
  meshNames: (partId: string) => string[];
  tool?: ToolPlay | null;
  samplesPerSecond?: number;
}

const changes = (values: number[], stride: number): boolean =>
  values.some((value, i) => Math.abs(value - values[i % stride]!) > 1e-9);

export function stepDuration(model: Model, index: number): number {
  return model.steps[index]?.anim.duration_s ?? DEFAULT_DURATION_S;
}

export function buildStepClip(input: ClipInput): AnimationClip {
  const { model, index, homes, nodeName, meshNames } = input;
  const step = model.steps[index];
  if (!step) throw new Error(`no step at index ${index}`);
  const duration = stepDuration(model, index);
  const rate = input.samplesPerSecond ?? SAMPLES_PER_SECOND;
  const start = poseAfter(model, index);
  const moved = model.parts.has(step.anim.target) ? subtree(model, step.anim.target) : [];
  const tool = input.tool && !moved.includes(input.tool.partId) && homes[input.tool.partId] ? input.tool : null;
  // A tool with a place to work goes first: the part waits `lead` seconds, then makes its own move.
  const lead = tool?.work ? TOOL_TIME_S : 0;
  const total = lead + duration;
  const frames = Math.max(2, Math.ceil(total * rate));
  const times = Array.from({ length: frames + 1 }, (_, i) => (total * i) / frames);
  const samples = times.map((time) => applyStep(model, start, index, easeInOut((time - lead) / duration)));
  const tracks: KeyframeTrack[] = [];

  for (const id of moved) {
    const home = homes[id];
    if (!home) continue;
    const placed = samples.map((pose) => sceneTransform(home, pose.rigid[id]!));
    const positions = placed.flatMap((p) => p.position);
    const quaternions = placed.flatMap((p) => p.quaternion);
    if (changes(positions, 3)) tracks.push(new VectorKeyframeTrack(`${nodeName(id)}.position`, times, positions));
    if (changes(quaternions, 4)) {
      tracks.push(new QuaternionKeyframeTrack(`${nodeName(id)}.quaternion`, times, quaternions));
    }
    if (step.anim.type === "fade_in" || step.anim.type === "fade_out") {
      // Opacity lives on materials, so the track binds to each mesh of the part: its node may be a group.
      const opacities = samples.map((pose) => pose.opacity[id]!);
      for (const mesh of meshNames(id)) tracks.push(new NumberKeyframeTrack(`${mesh}.material.opacity`, times, opacities));
    }
  }

  if (tool) {
    const rest = sceneTransform(homes[tool.partId]!, start.rigid[tool.partId]!);
    const name = nodeName(tool.partId);
    const work = tool.work;
    if (work) {
      // Go to the part, work there, come back: the tool is at rest again before the part moves.
      const toolFrames = Math.max(4, Math.ceil(lead * rate));
      const toolTimes = Array.from({ length: toolFrames + 1 }, (_, i) => (lead * i) / toolFrames);
      const tip = work.tip ?? ZERO;
      const tipAtWork = rotate(work.quaternion, tip);
      const placed = toolTimes.map((time): SceneTransform => {
        const away = toolAway(time, lead);
        if (away < 1) {
          return {
            position: lerp(rest.position, work.position, away),
            quaternion: slerp(rest.quaternion, work.quaternion, away),
          };
        }
        const done = (time / lead - TOOL_TRAVEL) / (1 - 2 * TOOL_TRAVEL);
        const quaternion = multiply(work.quaternion, axisAngle(tool.axisLocal, toolAngle(tool.anim, done)));
        // The turn is about the tip, not about the middle of the tool: a spudger's tip stays under the edge
        // it pries, and a screwdriver, which spins about the line through its tip, does not move at all.
        return { position: add(work.position, sub(tipAtWork, rotate(quaternion, tip))), quaternion };
      });
      tracks.push(new VectorKeyframeTrack(`${name}.position`, toolTimes, placed.flatMap((p) => p.position)));
      tracks.push(new QuaternionKeyframeTrack(`${name}.quaternion`, toolTimes, placed.flatMap((p) => p.quaternion)));
    } else {
      const quaternions = times.flatMap((time) =>
        multiply(rest.quaternion, axisAngle(tool.axisLocal, toolAngle(tool.anim, time / duration))),
      );
      tracks.push(new QuaternionKeyframeTrack(`${name}.quaternion`, times, quaternions));
    }
  }

  return new AnimationClip(step.id, total, tracks);
}
