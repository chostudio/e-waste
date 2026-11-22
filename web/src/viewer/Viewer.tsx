// The 3D manual (web-client requirements 6 to 8): load the static GLB, map manifest part ids to nodes, and on
// every step snap all parts to their pose after the previous step, then play this step's clip once, held on its
// last frame. Earlier parts are ghosted, the step's part is outlined and tinted, its tool comes to the part and
// works on it, and the camera frames what moves, whatever the screen's shape.
import { CameraControls, type CameraControlsImpl, Outlines, PerformanceMonitor, useGLTF } from "@react-three/drei";
import { Canvas, createPortal, type RootState, useFrame, useThree } from "@react-three/fiber";
import { Component, Fragment, type ReactNode, Suspense, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { type AnimationAction, type AnimationClip, AnimationMixer, LoopOnce, PMREMGenerator } from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import type { ModelManifest, Vec3 } from "../api/contracts";
import { enclose, FOV_DEG, frame, overviewCamera, partSphere, presetToScene, type Sphere } from "./camera";
import { buildStepClip, sceneTransform, type ToolPlay } from "./clip";
import { fromScene, toScene } from "./coords";
import { add, scale } from "./math";
import {
  buildModel,
  centreOf,
  displayOpacity,
  explodeOffset,
  ghostedParts,
  IDENTITY_RIGID,
  initialPose,
  type Model,
  poseAfter,
  subtree,
} from "./pose";
import { buildRig, disposeRig, placePart, type Rig, setPartGlow, setPartOpacity } from "./rig";
import { FLIPFLOPS, fallbackPixelRatio, maxPixelRatio } from "./quality";
import { tipSign, toolAxis, toolPartFor, toolWork } from "./tools";

/** The longest frame the step player advances by: after an idle spell the first frame's delta is huge. */
const MAX_FRAME_S = 1 / 20;

export interface ViewerProps {
  manifest: ModelManifest;
  glbUrl: string;
  /** Index into manifest.steps; -1 shows the assembled device from the overview camera. */
  stepIndex: number;
  /** Changes when the same step should play again. */
  playToken: number;
  /** Explode slider, 0..1. */
  explode: number;
  /** StepGraph `tool` text per step id, for the tool table. Keep the object stable between renders. */
  toolTexts: Record<string, string | null | undefined>;
  onLoaded?: (missingParts: string[]) => void;
}

function addRoomEnvironment(state: RootState) {
  // Metallic parts render black without an environment map; RoomEnvironment needs no network fetch.
  const pmrem = new PMREMGenerator(state.gl);
  const room = new RoomEnvironment();
  state.scene.environment = pmrem.fromScene(room, 0.04).texture;
  // The room's ceiling light, mirrored in flat metal seen from above, washes a whole top view out to white.
  state.scene.environmentIntensity = 0.5;
  room.dispose();
  pmrem.dispose();
}

class ViewerErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  override state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  override render() {
    if (this.state.failed) return <p className="viewer-message">The 3D model could not be loaded.</p>;
    return this.props.children;
  }
}

interface ToolUse {
  play: ToolPlay;
  /** The tool where it works, as a ball in manifest space, for the camera; null when it plays at rest. */
  ball: Sphere | null;
}

/**
 * The tool of a step and where it works: on the face the part is reached from, which is its underside when the
 * step takes the part out downwards. The work place ignores the explode slider.
 */
function planTool(
  manifest: ModelManifest,
  model: Model,
  rig: Rig,
  stepIndex: number,
  toolTexts: ViewerProps["toolTexts"],
): ToolUse | null {
  const step = model.steps[stepIndex];
  const toolAnim = step?.anim.tool_anim;
  if (!step || !toolAnim || toolAnim === "none") return null;
  const toolId = toolPartFor(toolAnim, toolTexts[step.id], new Set(rig.parts.keys()));
  const toolPart = toolId ? rig.parts.get(toolId) : undefined;
  if (!toolPart) return null;
  const play: ToolPlay = { partId: toolPart.id, anim: toolAnim, axisLocal: toolAxis(toolPart.extents, toolAnim) };
  const target = manifest.parts.find((part) => part.id === step.anim.target);
  const positions = toolPart.meshes[0]?.geometry.getAttribute("position")?.array;
  if (!target || !positions || !model.parts.has(target.id)) return { play, ball: null };

  // The tool's tip is at one end of its longest side.
  const long = toolAxis(toolPart.extents, "screwdriver_spin");
  const axis = long.indexOf(1) as 0 | 1 | 2;
  const tipLocal = scale(long, tipSign(positions, axis));
  const length = toolPart.extents[axis]!;
  const downwards = step.anim.type === "translate" && (step.anim.vector_mm?.[2] ?? 0) < 0;
  const side = downwards ? -1 : 1;
  const half = (target.bbox_mm.max[2]! - target.bbox_mm.min[2]!) / 2;
  const spot = add(centreOf(model, poseAfter(model, stepIndex), target.id), [0, 0, side * half]);
  const work = toolWork(toolAnim, toScene(spot), tipLocal, length, side);
  return { play: { ...play, work }, ball: { centre: fromScene(work.position), radius: length / 2 / 0.001 } };
}

function StepPlayer({ manifest, glbUrl, stepIndex, playToken, explode, toolTexts, onLoaded }: ViewerProps) {
  // No Draco: its decoder would come from a CDN. Meshopt's decoder ships in the bundle.
  const gltf = useGLTF(glbUrl, false, true);
  const rig = useMemo(() => buildRig(gltf.scene, manifest), [gltf.scene, manifest]);
  const model = useMemo(() => buildModel(manifest, rig.parents), [manifest, rig]);
  const homes = useMemo(() => Object.fromEntries([...rig.parts].map(([id, part]) => [id, part.home])), [rig]);
  const mixer = useMemo(() => new AnimationMixer(rig.root), [rig]);
  const tool = useMemo(() => planTool(manifest, model, rig, stepIndex, toolTexts), [manifest, model, rig, stepIndex, toolTexts]);
  const sceneRadius = useMemo(() => enclose(manifest.parts.map((part) => partSphere(part))).radius, [manifest]);
  const invalidate = useThree((state) => state.invalidate);
  const clock = useThree((state) => state.clock);
  const aspect = useThree((state) => state.size.width / Math.max(1, state.size.height));
  const controls = useThree((state) => state.controls) as CameraControlsImpl | null;
  const action = useRef<AnimationAction | null>(null);
  const clip = useRef<AnimationClip | null>(null);
  const placed = useRef(false);

  useEffect(() => {
    onLoaded?.(rig.missing);
  }, [rig, onLoaded]);

  useEffect(
    () => () => {
      mixer.stopAllAction();
      mixer.uncacheRoot(rig.root);
      disposeRig(rig);
    },
    [mixer, rig],
  );

  // Snap to the pose after step k-1, then play step k.
  useLayoutEffect(() => {
    mixer.stopAllAction();
    if (clip.current) mixer.uncacheClip(clip.current);
    clip.current = null;
    action.current = null;

    const step = model.steps[stepIndex];
    const pose = stepIndex >= 0 ? poseAfter(model, stepIndex) : initialPose(model);
    const ghosts = ghostedParts(model, stepIndex);
    // The tool of this step is in use, so it is solid even where the rest of the bench is ghosted.
    if (tool) ghosts.delete(tool.play.partId);
    const lit = new Set(step && model.parts.has(step.anim.target) ? subtree(model, step.anim.target) : []);
    for (const [id, part] of rig.parts) {
      placePart(part, sceneTransform(part.home, pose.rigid[id] ?? IDENTITY_RIGID));
      setPartOpacity(part, displayOpacity(pose.opacity[id] ?? 1, ghosts.has(id)));
      setPartGlow(part, lit.has(id));
    }

    if (step) {
      if (step.anim.type === "fade_in" || step.anim.type === "fade_out") {
        for (const id of model.parts.has(step.anim.target) ? subtree(model, step.anim.target) : []) {
          const part = rig.parts.get(id);
          if (part) setPartOpacity(part, pose.opacity[id] ?? 1, true);
        }
      }
      const built = buildStepClip({
        model,
        index: stepIndex,
        homes,
        nodeName: (id) => rig.parts.get(id)?.object.uuid ?? id,
        meshNames: (id) => rig.parts.get(id)?.meshes.map((mesh) => mesh.uuid) ?? [],
        tool: tool?.play ?? null,
      });
      const played = mixer.clipAction(built);
      played.setLoop(LoopOnce, 1);
      played.clampWhenFinished = true;
      played.play();
      clip.current = built;
      action.current = played;
    }
    clock.getDelta(); // the next frame's delta must not include the idle time before this tap
    invalidate();
  }, [rig, model, homes, mixer, tool, stepIndex, playToken, clock, invalidate]);

  // The camera frames what the step moves, from its start to its end, with the tool at work; the overview frames
  // every part. Both follow the explode slider.
  useEffect(() => {
    if (!controls) return;
    const offset = (id: string): Vec3 => explodeOffset(model, id, explode);
    const step = manifest.steps[stepIndex];
    let balls: Sphere[];
    if (step && model.parts.has(step.anim.target)) {
      const poses = [poseAfter(model, stepIndex), poseAfter(model, stepIndex + 1)];
      balls = tool?.ball ? [tool.ball] : [];
      for (const id of subtree(model, step.anim.target)) {
        const part = manifest.parts.find((each) => each.id === id);
        if (!part) continue;
        const radius = partSphere(part).radius;
        for (const pose of poses) balls.push({ centre: add(centreOf(model, pose, id), offset(id)), radius });
      }
    } else {
      balls = manifest.parts.map((part) => partSphere(part, offset(part.id)));
    }
    const view = presetToScene(frame(balls, sceneRadius, aspect, step ? manifest.cameras[step.camera] : undefined));
    // Jump on the first placement, glide after that.
    void controls.setLookAt(...view.position, ...view.target, placed.current);
    placed.current = true;
    clock.getDelta();
    invalidate();
  }, [controls, manifest, model, tool, sceneRadius, aspect, stepIndex, playToken, explode, clock, invalidate]);

  // Explode slider: each part's wrapper moves by its explode offset (a child's adds its parent's).
  useEffect(() => {
    for (const [id, part] of rig.parts) part.wrapper.position.set(...toScene(explodeOffset(model, id, explode)));
    invalidate();
  }, [rig, model, explode, invalidate]);

  useFrame((_, delta) => {
    const running = action.current;
    if (!running) return;
    mixer.update(Math.min(delta, MAX_FRAME_S));
    if (running.isRunning()) invalidate();
    else action.current = null;
  });

  const target = model.steps[stepIndex]?.anim.target;
  // Every mesh of the target part, also when its node is a group of meshes.
  const outlined = target ? (rig.parts.get(target)?.meshes ?? []) : [];
  return (
    <>
      <primitive object={rig.root} />
      {outlined.map((mesh) => (
        <Fragment key={mesh.uuid}>{createPortal(<Outlines thickness={4} color="#ff9f1a" />, mesh)}</Fragment>
      ))}
    </>
  );
}

export function ManualViewer(props: ViewerProps) {
  const deviceRatio = typeof window === "undefined" ? 1 : window.devicePixelRatio;
  const maxDpr = maxPixelRatio(deviceRatio);
  const [dpr, setDpr] = useState(maxDpr);
  // Where the camera is before the model has loaded; the step player frames the view once it has.
  const overview = useMemo(() => presetToScene(overviewCamera(props.manifest.parts)), [props.manifest]);
  return (
    <ViewerErrorBoundary>
      <Canvas
        frameloop="demand"
        dpr={dpr}
        camera={{ fov: FOV_DEG, near: 0.005, far: 50, position: overview.position }}
        onCreated={addRoomEnvironment}
      >
        {/* After FLIPFLOPS swings the monitor stops and onFallback settles the ratio, so a phone near the
            thresholds does not switch between 1 and 2 forever. */}
        <PerformanceMonitor
          flipflops={FLIPFLOPS}
          onDecline={() => setDpr(1)}
          onIncline={() => setDpr(maxDpr)}
          onFallback={() => setDpr(fallbackPixelRatio(deviceRatio))}
        />
        <color attach="background" args={["#14161a"]} />
        <ambientLight intensity={0.35} />
        <directionalLight position={[0.3, 0.5, 0.2]} intensity={1.5} />
        <directionalLight position={[-0.3, -0.2, -0.3]} intensity={0.45} />
        <Suspense fallback={null}>
          <StepPlayer {...props} />
        </Suspense>
        <CameraControls makeDefault minDistance={0.02} maxDistance={3} />
      </Canvas>
    </ViewerErrorBoundary>
  );
}
