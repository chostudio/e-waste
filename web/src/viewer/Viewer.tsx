// The 3D manual (web-client requirements 6 to 8): load the static GLB, map manifest part ids to nodes, and on
// every step snap all parts to their pose after the previous step, then play this step's clip once, held on its
// last frame. Earlier parts are ghosted, the step's part is outlined, and the camera moves to the step's preset.
import { CameraControls, type CameraControlsImpl, Outlines, PerformanceMonitor, useGLTF } from "@react-three/drei";
import { Canvas, createPortal, type RootState, useFrame, useThree } from "@react-three/fiber";
import { Component, Fragment, type ReactNode, Suspense, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { type AnimationAction, type AnimationClip, AnimationMixer, LoopOnce, PMREMGenerator } from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import type { ModelManifest } from "../api/contracts";
import { FOV_DEG, overviewCamera, presetToScene, type SceneCamera } from "./camera";
import { buildStepClip, sceneTransform, type ToolPlay } from "./clip";
import { toScene } from "./coords";
import {
  buildModel,
  displayOpacity,
  explodeOffset,
  ghostedParts,
  IDENTITY_RIGID,
  initialPose,
  poseAfter,
  subtree,
} from "./pose";
import { buildRig, disposeRig, placePart, setPartOpacity } from "./rig";
import { FLIPFLOPS, fallbackPixelRatio, maxPixelRatio } from "./quality";
import { toolAxis, toolPartFor } from "./tools";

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

function StepPlayer({ manifest, glbUrl, stepIndex, playToken, explode, toolTexts, onLoaded, overview }: ViewerProps & { overview: SceneCamera }) {
  // No Draco: its decoder would come from a CDN. Meshopt's decoder ships in the bundle.
  const gltf = useGLTF(glbUrl, false, true);
  const rig = useMemo(() => buildRig(gltf.scene, manifest), [gltf.scene, manifest]);
  const model = useMemo(() => buildModel(manifest, rig.parents), [manifest, rig]);
  const homes = useMemo(() => Object.fromEntries([...rig.parts].map(([id, part]) => [id, part.home])), [rig]);
  const mixer = useMemo(() => new AnimationMixer(rig.root), [rig]);
  const invalidate = useThree((state) => state.invalidate);
  const clock = useThree((state) => state.clock);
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

    const pose = stepIndex >= 0 ? poseAfter(model, stepIndex) : initialPose(model);
    const ghosts = ghostedParts(model, stepIndex);
    for (const [id, part] of rig.parts) {
      placePart(part, sceneTransform(part.home, pose.rigid[id] ?? IDENTITY_RIGID));
      setPartOpacity(part, displayOpacity(pose.opacity[id] ?? 1, ghosts.has(id)));
    }

    const step = model.steps[stepIndex];
    if (step) {
      if (step.anim.type === "fade_in" || step.anim.type === "fade_out") {
        for (const id of model.parts.has(step.anim.target) ? subtree(model, step.anim.target) : []) {
          const part = rig.parts.get(id);
          if (part) setPartOpacity(part, pose.opacity[id] ?? 1, true);
        }
      }
      const toolAnim = step.anim.tool_anim;
      const toolId = toolPartFor(toolAnim, toolTexts[step.id], new Set(rig.parts.keys()));
      const toolPart = toolId ? rig.parts.get(toolId) : undefined;
      const tool: ToolPlay | null =
        toolPart && toolAnim && toolAnim !== "none"
          ? { partId: toolPart.id, anim: toolAnim, axisLocal: toolAxis(toolPart.extents, toolAnim) }
          : null;
      const built = buildStepClip({
        model,
        index: stepIndex,
        homes,
        nodeName: (id) => rig.parts.get(id)?.object.uuid ?? id,
        meshNames: (id) => rig.parts.get(id)?.meshes.map((mesh) => mesh.uuid) ?? [],
        tool,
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
  }, [rig, model, homes, mixer, stepIndex, playToken, toolTexts, clock, invalidate]);

  // Camera preset for the step (or the overview), with a smooth move.
  useEffect(() => {
    if (!controls) return;
    const step = manifest.steps[stepIndex];
    const preset = step ? manifest.cameras[step.camera] : undefined;
    const view = preset ? presetToScene(preset) : overview;
    // Jump on the first placement, glide after that.
    void controls.setLookAt(...view.position, ...view.target, placed.current);
    placed.current = true;
    clock.getDelta();
    invalidate();
  }, [controls, manifest, stepIndex, playToken, overview, clock, invalidate]);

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
        <ambientLight intensity={0.6} />
        <directionalLight position={[0.3, 0.5, 0.2]} intensity={2.2} />
        <directionalLight position={[-0.3, -0.2, -0.3]} intensity={0.6} />
        <Suspense fallback={null}>
          <StepPlayer {...props} overview={overview} />
        </Suspense>
        <CameraControls makeDefault minDistance={0.02} maxDistance={3} />
      </Canvas>
    </ViewerErrorBoundary>
  );
}
