// The 3D manual (web-client requirements 6 to 8): load the static GLB, map manifest part ids to nodes, and on
// every step snap all parts to their pose after the previous step, then play this step's clip once, held on its
// last frame. Earlier parts are ghosted, the step's part is outlined and tinted, its tool comes to the part and
// works on it, and the camera frames what moves, whatever the screen's shape.
import {
  CameraControls,
  type CameraControlsImpl,
  ContactShadows,
  Outlines,
  PerformanceMonitor,
  useGLTF,
} from "@react-three/drei";
import { Canvas, createPortal, type RootState, useFrame, useThree } from "@react-three/fiber";
import { Component, Fragment, type ReactNode, Suspense, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import {
  type AnimationAction,
  type AnimationClip,
  AnimationMixer,
  CanvasTexture,
  type Group,
  LoopOnce,
  PMREMGenerator,
  SRGBColorSpace,
  Vector3,
} from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import type { ModelManifest, Vec3 } from "../api/contracts";
import { enclose, FOV_DEG, frame, overviewCamera, partSphere, presetToScene, type Sphere } from "./camera";
import { buildStepClip, sceneTransform, TOOL_TIME_S, type ToolPlay, toolAway } from "./clip";
import { fromScene, METRES_PER_MM, toScene } from "./coords";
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
import { initialQuality, nextQuality, type Report } from "./quality";
import { planWork, toolAxis, toolPartFor } from "./tools";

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
  /** The part the tool works on. */
  target: string;
  /**
   * The tool where it works, as a ball in manifest space, for the camera; null when it plays at rest. Like the
   * work place itself it leaves the explode slider out: the tool's wrapper carries the part's offset.
   */
  ball: Sphere | null;
}

/**
 * The tool of a step and where it works: on the face the part is reached from, which is its underside when the
 * step takes the part out downwards (tools.ts, planWork).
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
  if (!target || !positions || !model.parts.has(target.id)) return { play, target: step.anim.target, ball: null };

  const half = (target.bbox_mm.max[2]! - target.bbox_mm.min[2]!) / 2;
  const centre = centreOf(model, poseAfter(model, stepIndex), target.id);
  const { length, ...work } = planWork(toolAnim, step.anim, centre, half, { extents: toolPart.extents, positions });
  const ball = { centre: fromScene(work.position), radius: length / 2 / METRES_PER_MM };
  return { play: { ...play, work }, target: target.id, ball };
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
  /** The step and play the camera last framed, to tell a new step from a move of the slider. */
  const framed = useRef<string | null>(null);
  /** The slider's value for code that runs per frame. */
  const exploded = useRef(explode);
  exploded.current = explode;

  // While a tool is at the part, its wrapper carries the part's explode offset, by the share the tool is away
  // from its rest place: the part is drawn at that offset, and the tool must meet it there, not at the
  // unexploded place. `time` is how far the step's clip has played.
  const carryTool = (time: number) => {
    const used = tool?.play.work ? rig.parts.get(tool.play.partId) : undefined;
    if (!tool || !used) return;
    const carried = scale(explodeOffset(model, tool.target, exploded.current), toolAway(time, TOOL_TIME_S));
    used.wrapper.position.set(...toScene(add(explodeOffset(model, used.id, exploded.current), carried)));
  };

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
      // Also the tool of a step that was cut short: it goes back to its own offset.
      part.wrapper.position.set(...toScene(explodeOffset(model, id, exploded.current)));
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
      balls = tool?.ball ? [{ centre: add(tool.ball.centre, offset(tool.target)), radius: tool.ball.radius }] : [];
      for (const id of subtree(model, step.anim.target)) {
        const part = manifest.parts.find((each) => each.id === id);
        if (!part) continue;
        const radius = partSphere(part).radius;
        for (const pose of poses) balls.push({ centre: add(centreOf(model, pose, id), offset(id)), radius });
      }
    } else {
      balls = manifest.parts.map((part) => partSphere(part, offset(part.id)));
    }
    // A new step, or the same one played again, looks from its preset's side. A move of the slider or a turn
    // of the phone only refits the distance: the side the user has turned the view to stays.
    const key = `${stepIndex}:${playToken}`;
    const sameStep = framed.current === key;
    let side = step ? manifest.cameras[step.camera] : undefined;
    if (sameStep) {
      const from = controls.getPosition(new Vector3());
      const to = controls.getTarget(new Vector3());
      side = { position: fromScene([from.x, from.y, from.z]), target: fromScene([to.x, to.y, to.z]) };
    }
    const view = presetToScene(frame(balls, sceneRadius, aspect, side));
    // Jump on the first placement, glide after that.
    void controls.setLookAt(...view.position, ...view.target, placed.current);
    placed.current = true;
    framed.current = key;
    // Not on a move of the slider: resetting the clock on every tick would starve a clip that is playing.
    if (!sameStep) clock.getDelta();
    invalidate();
  }, [controls, manifest, model, tool, sceneRadius, aspect, stepIndex, playToken, explode, clock, invalidate]);

  // Explode slider: each part's wrapper moves by its explode offset (a child's adds its parent's).
  useEffect(() => {
    for (const [id, part] of rig.parts) part.wrapper.position.set(...toScene(explodeOffset(model, id, explode)));
    carryTool(action.current?.time ?? 0);
    invalidate();
    // carryTool reads the same rig, model and tool as this effect, and the slider through a ref.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rig, model, tool, explode, invalidate]);

  useFrame((_, delta) => {
    const running = action.current;
    if (!running) return;
    mixer.update(Math.min(delta, MAX_FRAME_S));
    carryTool(running.time);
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

/** The bench is the plane the device's underside lies on: y = 0 in the scene. */
const BENCH_SIZE_M = 0.8;
const BENCH_REACH_M = 0.3;

/** The page's background colour, which the bench fades into at its rim. */
const BACKGROUND = "#14161a";

/** A picture of a pool of light: brightest in the middle, the background's own colour at the rim. */
function poolOfLight(): CanvasTexture {
  const size = 256;
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  const context = canvas.getContext("2d");
  if (context) {
    const pool = context.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
    pool.addColorStop(0, "#3b404b");
    pool.addColorStop(0.5, "#24272e");
    pool.addColorStop(1, BACKGROUND);
    context.fillStyle = pool;
    context.fillRect(0, 0, size, size);
  }
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  return texture;
}

/**
 * The bench: a pool of light under the device and a soft shadow of everything that stands or hovers over it.
 * On a flat dark background the parts float, a shadow has nothing to fall on, and a part that lifts off shows
 * no sign of having left. Both are hidden while the camera looks from under the bench, as it does for the board
 * on the drive's underside: seen from below they would lie over the very part the step is about.
 */
function BenchShadow() {
  const group = useRef<Group>(null);
  const pool = useMemo(poolOfLight, []);
  useEffect(() => () => pool.dispose(), [pool]);
  useFrame(({ camera }) => {
    if (group.current) group.current.visible = camera.position.y > 0.002;
  });
  return (
    <group ref={group}>
      {/* Drawn first and without depth, as a backdrop: a part that drops under the bench stays in view. */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.0016, 0]} renderOrder={-1}>
        <circleGeometry args={[BENCH_SIZE_M * 0.6, 48]} />
        <meshBasicMaterial map={pool} toneMapped={false} depthWrite={false} />
      </mesh>
      <ContactShadows
        position={[0, -0.0008, 0]}
        scale={BENCH_SIZE_M}
        far={BENCH_REACH_M}
        blur={2.4}
        opacity={0.55}
        resolution={512}
      />
    </group>
  );
}

export function ManualViewer(props: ViewerProps) {
  const deviceRatio = typeof window === "undefined" ? 1 : window.devicePixelRatio;
  const [quality, setQuality] = useState(() => initialQuality(deviceRatio));
  const report = (what: Report) => setQuality((now) => nextQuality(now, what, deviceRatio));
  // Where the camera is before the model has loaded; the step player frames the view once it has.
  const overview = useMemo(() => presetToScene(overviewCamera(props.manifest.parts)), [props.manifest]);
  return (
    <ViewerErrorBoundary>
      <Canvas
        frameloop="demand"
        dpr={quality.ratio}
        camera={{ fov: FOV_DEG, near: 0.005, far: 50, position: overview.position }}
        onCreated={addRoomEnvironment}
      >
        {/* The monitor only reports; nextQuality decides. The monitor's own flipflops counter counts every
            report, also a row of good ones, and would settle a fast phone below its full ratio. */}
        <PerformanceMonitor onDecline={() => report("down")} onIncline={() => report("up")} />
        <color attach="background" args={[BACKGROUND]} />
        <ambientLight intensity={0.35} />
        <directionalLight position={[0.3, 0.5, 0.2]} intensity={1.5} />
        <directionalLight position={[-0.3, -0.2, -0.3]} intensity={0.45} />
        <Suspense fallback={null}>
          <StepPlayer {...props} />
        </Suspense>
        <BenchShadow />
        <CameraControls makeDefault minDistance={0.02} maxDistance={3} />
      </Canvas>
    </ViewerErrorBoundary>
  );
}
