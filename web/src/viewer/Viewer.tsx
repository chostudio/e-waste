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
  AdditiveBlending,
  type AnimationAction,
  type AnimationClip,
  AnimationMixer,
  BackSide,
  DataTexture,
  type Group,
  LinearFilter,
  LoopOnce,
  type Material,
  Mesh,
  MultiplyBlending,
  type Object3D,
  PMREMGenerator,
  ShaderMaterial,
  SRGBColorSpace,
  Vector3,
  WebGLRenderTarget,
} from "three";
import { GTAOPass } from "three/examples/jsm/postprocessing/GTAOPass.js";
import { FullScreenQuad } from "three/examples/jsm/postprocessing/Pass.js";
import type { ModelManifest, Vec3 } from "../api/contracts";
import { ACCENT, BACKGROUND, channels } from "../theme";
import {
  enclose,
  FINISHED_SIDE,
  FOV_DEG,
  focalShift,
  frame,
  openView,
  overviewCamera,
  partSphere,
  presetToScene,
  type Sphere,
} from "./camera";
import { buildStepClip, sceneTransform, TOOL_TIME_S, type ToolPlay, toolAway } from "./clip";
import { fromScene, METRES_PER_MM, toScene } from "./coords";
import { add, scale } from "./math";
import {
  buildModel,
  buildParts,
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
import { dressRig } from "./finish";
import { buildRig, disposeRig, placePart, type Rig, setPartGlow, setPartOpacity } from "./rig";
import { initialQuality, nextQuality, occlusionOn, type Report } from "./quality";
import { buildStudio } from "./studio";
import { radialPixels, type Rgba8 } from "./surface";
import { planWork, toolAxis, toolPartFor } from "./tools";

/**
 * How bright the frame is after tone mapping (three.js's filmic curve, which react-three-fiber sets). Under 1:
 * the lid's top, mirroring the key, must stay below white, with room above it for the platter's highlight.
 */
const EXPOSURE = 0.92;
/** How much the baked studio is blurred at its sharpest: enough to hide the bake's texels in the platter. */
const STUDIO_BLUR = 0.02;

/** The backdrop, in the page's own blue paper (--bg, theme.ts): its middle, and its darker corners. */
const BACKDROP_MIDDLE: Rgba8 = [...channels(BACKGROUND), 255];
// The corners fall only to the sheet's own surface (--surface #0a2a66), so the 3D view sits on the same paper as
// every other screen instead of a darker vignette.
const BACKDROP_CORNER: Rgba8 = [226, 226, 224, 255];
/** What the pool of light on the bench adds to the backdrop at its middle: a little more of the paper's blue. */
const POOL_LIGHT: Rgba8 = [10, 10, 10, 255];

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
  /** Pixels of the canvas's height that the step panel lies over; the camera frames the part above it. */
  covered?: number;
  /** After the last step: the finished build alone, everything else put away, seen from the front and turning. */
  finished?: boolean;
}

/** How fast the finished build turns, in radians a second: once round in about 25 s. */
const SPIN_RAD_PER_S = 0.25;

export function addStudio(state: RootState) {
  // Metal shows what is around it and is black with nothing there. The studio is built in code (studio.ts) and
  // baked once, here: no network fetch, and nothing more to pay for it per frame than for any environment map.
  const pmrem = new PMREMGenerator(state.gl);
  const studio = buildStudio();
  state.scene.environment = pmrem.fromScene(studio.scene, STUDIO_BLUR).texture;
  state.gl.toneMappingExposure = EXPOSURE;
  studio.dispose();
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

function StepPlayer({
  manifest,
  glbUrl,
  stepIndex,
  playToken,
  explode,
  toolTexts,
  onLoaded,
  covered = 0,
  finished = false,
}: ViewerProps) {
  // No Draco: its decoder would come from a CDN. Meshopt's decoder ships in the bundle.
  const gltf = useGLTF(glbUrl, false, true);
  const [rig, undress] = useMemo(() => {
    const built = buildRig(gltf.scene, manifest);
    return [built, dressRig(built)] as const;
  }, [gltf.scene, manifest]);
  const model = useMemo(() => buildModel(manifest, rig.parents), [manifest, rig]);
  const homes = useMemo(() => Object.fromEntries([...rig.parts].map(([id, part]) => [id, part.home])), [rig]);
  const mixer = useMemo(() => new AnimationMixer(rig.root), [rig]);
  const tool = useMemo(() => planTool(manifest, model, rig, stepIndex, toolTexts), [manifest, model, rig, stepIndex, toolTexts]);
  const sceneRadius = useMemo(() => enclose(manifest.parts.map((part) => partSphere(part))).radius, [manifest]);
  const invalidate = useThree((state) => state.invalidate);
  const clock = useThree((state) => state.clock);
  const width = useThree((state) => state.size.width);
  const height = useThree((state) => state.size.height);
  const open = useMemo(() => openView(width, height, covered), [width, height, covered]);
  /** The finished build; a manual without build steps keeps the whole device. */
  const kept = useMemo(() => {
    const built = buildParts(model);
    return built.size > 0 ? built : new Set(model.parts.keys());
  }, [model]);
  const still = useMemo(() => typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches, []);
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
      undress();
    },
    [mixer, rig, undress],
  );

  // Snap to the pose after step k-1, then play step k.
  useLayoutEffect(() => {
    mixer.stopAllAction();
    if (clip.current) mixer.uncacheClip(clip.current);
    clip.current = null;
    action.current = null;

    if (finished) {
      // Every step done: the build stands as the last step left it, and the rest of the bench is put away.
      const end = poseAfter(model, model.steps.length);
      for (const [id, part] of rig.parts) {
        placePart(part, sceneTransform(part.home, end.rigid[id] ?? IDENTITY_RIGID));
        setPartOpacity(part, kept.has(id) ? (end.opacity[id] ?? 1) : 0);
        setPartGlow(part, false);
        part.wrapper.position.set(...toScene(explodeOffset(model, id, exploded.current)));
      }
      clock.getDelta();
      invalidate();
      return;
    }

    const step = model.steps[stepIndex];
    const pose = stepIndex >= 0 ? poseAfter(model, stepIndex) : initialPose(model);
    const ghosts = ghostedParts(model, stepIndex);
    // The tool of this step is in use, so it is solid even where the rest of the bench is ghosted.
    if (tool) ghosts.delete(tool.play.partId);
    const lit = new Set(step && model.parts.has(step.anim.target) ? subtree(model, step.anim.target) : []);
    for (const [id, part] of rig.parts) {
      placePart(part, sceneTransform(part.home, pose.rigid[id] ?? IDENTITY_RIGID));
      // In a build step the teardown's leftovers are put away entirely: their ghosts only clutter the new build.
      const putAway = step?.phase === "build" && ghosts.has(id);
      setPartOpacity(part, putAway ? 0 : displayOpacity(pose.opacity[id] ?? 1, ghosts.has(id)));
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
  }, [rig, model, homes, mixer, tool, stepIndex, playToken, finished, kept, clock, invalidate]);

  // The camera frames what the step moves, from its start to its end, with the tool at work; the overview frames
  // every part, and the finish the finished build. All follow the explode slider, and all frame the part of the
  // canvas the step panel leaves open.
  useEffect(() => {
    if (!controls) return;
    const offset = (id: string): Vec3 => explodeOffset(model, id, explode);
    const step = finished ? undefined : manifest.steps[stepIndex];
    let balls: Sphere[];
    let side = step ? manifest.cameras[step.camera] : undefined;
    if (finished) {
      const end = poseAfter(model, model.steps.length);
      balls = manifest.parts
        .filter((part) => kept.has(part.id))
        .map((part) => ({ centre: add(centreOf(model, end, part.id), offset(part.id)), radius: partSphere(part).radius }));
      side = FINISHED_SIDE;
    } else if (step && model.parts.has(step.anim.target)) {
      balls = tool?.ball ? [{ centre: add(tool.ball.centre, offset(tool.target)), radius: tool.ball.radius }] : [];
      // A teardown step frames the part from where it sits in the device to where it is put. A build step
      // brings a part from the bench to the build: it frames where the part lands, with what is built so far,
      // so the build stays in the middle and the part flies in from the side.
      const building = model.steps[stepIndex]?.phase === "build";
      const poses = building ? [poseAfter(model, stepIndex + 1)] : [poseAfter(model, stepIndex), poseAfter(model, stepIndex + 1)];
      const subject = building ? buildParts(model, stepIndex) : new Set(subtree(model, step.anim.target));
      for (const part of manifest.parts) {
        if (!subject.has(part.id)) continue;
        const radius = partSphere(part).radius;
        for (const pose of poses) balls.push({ centre: add(centreOf(model, pose, part.id), offset(part.id)), radius });
      }
    } else {
      balls = manifest.parts.map((part) => partSphere(part, offset(part.id)));
    }
    // A new step, or the same one played again, looks from its preset's side. A move of the slider or a turn
    // of the phone only refits the distance: the side the user has turned the view to stays.
    const key = `${finished ? "finished" : stepIndex}:${playToken}`;
    const sameStep = framed.current === key;
    if (sameStep) {
      const from = controls.getPosition(new Vector3());
      const to = controls.getTarget(new Vector3());
      side = { position: fromScene([from.x, from.y, from.z]), target: fromScene([to.x, to.y, to.z]) };
    }
    const view = presetToScene(frame(balls, sceneRadius, open.aspect, side, open.fovDeg));
    const distance = Math.hypot(...view.position.map((each, axis) => each - view.target[axis]!));
    // Jump on the first placement, glide after that. The orbit stays centred on the subject; the shift only
    // moves the camera down, so the subject shows above the panel.
    void controls.setLookAt(...view.position, ...view.target, placed.current);
    void controls.setFocalOffset(0, focalShift(open, distance), 0, placed.current);
    placed.current = true;
    framed.current = key;
    // Not on a move of the slider: resetting the clock on every tick would starve a clip that is playing.
    if (!sameStep) clock.getDelta();
    invalidate();
  }, [controls, manifest, model, tool, sceneRadius, open, stepIndex, playToken, finished, kept, explode, clock, invalidate]);

  // Explode slider: each part's wrapper moves by its explode offset (a child's adds its parent's).
  useEffect(() => {
    for (const [id, part] of rig.parts) part.wrapper.position.set(...toScene(explodeOffset(model, id, explode)));
    carryTool(action.current?.time ?? 0);
    invalidate();
    // carryTool reads the same rig, model and tool as this effect, and the slider through a ref.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rig, model, tool, explode, invalidate]);

  useFrame((_, delta) => {
    // The finished build turns slowly on its own, unless the reader asked for less motion.
    if (finished && controls && !still) {
      void controls.rotate(Math.min(delta, MAX_FRAME_S) * SPIN_RAD_PER_S, 0, true);
      invalidate();
    }
    const running = action.current;
    if (!running) return;
    mixer.update(Math.min(delta, MAX_FRAME_S));
    carryTool(running.time);
    if (running.isRunning()) invalidate();
    else action.current = null;
  });

  const target = finished ? undefined : model.steps[stepIndex]?.anim.target;
  // Every mesh of the target part, also when its node is a group of meshes.
  const outlined = target ? (rig.parts.get(target)?.meshes ?? []) : [];
  return (
    <>
      <primitive object={rig.root} />
      {outlined.map((mesh) => (
        <Fragment key={mesh.uuid}>{createPortal(<Outlines thickness={4} color={ACCENT} />, mesh)}</Fragment>
      ))}
    </>
  );
}

/** The bench is the plane the device's underside lies on: y = 0 in the scene. */
const BENCH_SIZE_M = 0.8;
const BENCH_REACH_M = 0.3;

/** A round picture as a texture, in the screen's own colours. */
function roundTexture(inner: Rgba8, outer: Rgba8, core = 0): DataTexture {
  const size = 128;
  const texture = new DataTexture(radialPixels(size, inner, outer, core), size, size);
  texture.colorSpace = SRGBColorSpace;
  texture.magFilter = LinearFilter;
  texture.minFilter = LinearFilter;
  texture.needsUpdate = true;
  return texture;
}

/**
 * What is behind the bench: the page's blue paper in the middle of the view, darker in its corners, as a
 * studio's backdrop is. Stretched over the whole view, whatever its shape.
 */
function Backdrop() {
  const backdrop = useMemo(() => roundTexture(BACKDROP_MIDDLE, BACKDROP_CORNER), []);
  useEffect(() => () => backdrop.dispose(), [backdrop]);
  return <primitive attach="background" object={backdrop} />;
}

/**
 * The bench: a pool of light under the device and a soft shadow of everything that stands or hovers over it.
 * On a flat background the parts float, a shadow has nothing to fall on, and a part that lifts off shows
 * no sign of having left. Both are hidden while the camera looks from under the bench, as it does for the board
 * on the drive's underside: seen from below they would lie over the very part the step is about.
 */
function BenchShadow() {
  const group = useRef<Group>(null);
  const pool = useMemo(() => roundTexture(POOL_LIGHT, [0, 0, 0, 255], 0.12), []);
  useEffect(() => () => pool.dispose(), [pool]);
  useFrame(({ camera }) => {
    if (group.current) group.current.visible = camera.position.y > 0.002;
  });
  return (
    <group ref={group}>
      {/* Drawn first and without depth, as a backdrop: a part that drops under the bench stays in view. The
          pool's light is added to the backdrop behind it, so its rim, which adds nothing, cannot show. A
          material that is not `transparent` stays in the first, solid pass. */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.0016, 0]} renderOrder={-1}>
        <circleGeometry args={[BENCH_SIZE_M * 0.6, 48]} />
        <meshBasicMaterial map={pool} toneMapped={false} depthWrite={false} blending={AdditiveBlending} />
      </mesh>
      {/* Wide and soft, as under a large light: a hard small shadow reads as a sticker under the part. */}
      <ContactShadows
        position={[0, -0.0008, 0]}
        scale={BENCH_SIZE_M}
        far={BENCH_REACH_M}
        blur={3.2}
        opacity={0.72}
        resolution={512}
      />
    </group>
  );
}

/** How far, in metres, a surface looks for what shades it: a seventh of a 147 mm drive, the depth of its well. */
const OCCLUSION_RADIUS_M = 0.02;

/** A mesh is drawn opaque, writes depth and is not an inside-out hull (an outline); with several materials, every one. */
function isSolid(material: Material | Material[]): boolean {
  const all = Array.isArray(material) ? material : [material];
  return all.every((one) => !one.transparent && one.depthWrite && one.opacity >= 1 && one.side !== BackSide);
}

/** How dark the deepest corner may go: 1 lays the full occlusion on, 0 none. */
const OCCLUSION_STRENGTH = 1;

/** Lays the occlusion over what is already drawn: each pixel times its occlusion, 1 where nothing shades it. */
const OCCLUSION_OVERLAY = {
  vertexShader: "varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }",
  fragmentShader: `uniform sampler2D occlusion; uniform float strength; varying vec2 vUv;
    void main() { gl_FragColor = vec4(mix(vec3(1.0), texture2D(occlusion, vUv).rgb, strength), 1.0); }`,
};

/**
 * Ambient occlusion: corners, seams and the ground under a part go darker, as they do under a real studio's
 * light. Without it every face of a part is lit alike and the parts read as cut-outs. three.js's own GTAO pass
 * computes it; this component takes the frame over from the canvas (priority 1), draws the scene exactly as the
 * canvas would, and multiplies the occlusion over it. A composer with an output pass would tone-map the whole
 * frame once more, the backdrop and the light pool too, which the canvas leaves as they are: the blue went dark.
 */
function Occlusion() {
  const scene = useThree((state) => state.scene);
  const camera = useThree((state) => state.camera);
  const size = useThree((state) => state.size);
  const dpr = useThree((state) => state.viewport.dpr);
  const invalidate = useThree((state) => state.invalidate);
  const pass = useMemo(() => {
    const made = new GTAOPass(scene, camera);
    made.output = GTAOPass.OUTPUT.Off; // the pass only fills its own targets; the overlay draws the result
    made.updateGtaoMaterial({ radius: OCCLUSION_RADIUS_M, thickness: OCCLUSION_RADIUS_M, samples: 16 });
    return made;
  }, [scene, camera]);
  const overlay = useMemo(
    () =>
      new FullScreenQuad(
        new ShaderMaterial({
          ...OCCLUSION_OVERLAY,
          uniforms: { occlusion: { value: null }, strength: { value: OCCLUSION_STRENGTH } },
          blending: MultiplyBlending,
          premultipliedAlpha: true, // three's multiply blending: destination times source
          depthTest: false,
          depthWrite: false,
        }),
      ),
    [],
  );
  // The pass's own buffers are all it writes; these two are only there to fill its signature.
  const unused = useMemo(() => new WebGLRenderTarget(1, 1), []);
  useEffect(() => pass.setSize(Math.round(size.width * dpr), Math.round(size.height * dpr)), [pass, size, dpr]);
  // Drawn on demand: redraw once when the occlusion comes on and once when it goes off.
  useEffect(() => {
    invalidate();
    return () => invalidate();
  }, [invalidate]);
  useEffect(() => () => pass.dispose(), [pass]);
  useEffect(
    () => () => {
      overlay.material.dispose();
      overlay.dispose();
      unused.dispose();
    },
    [overlay, unused],
  );
  useFrame(({ gl }) => {
    gl.setRenderTarget(null);
    gl.render(scene, camera);
    // Only solid parts shade: a ghosted part, an outline, the light pool and the bench shadow are drawn see-through
    // or without depth, and in the pass's depth they would darken whatever lies under them.
    const hidden: Object3D[] = [];
    scene.traverseVisible((object) => {
      if (object instanceof Mesh && !isSolid(object.material)) hidden.push(object);
    });
    for (const object of hidden) object.visible = false;
    try {
      pass.render(gl, unused, unused, 0, false);
    } finally {
      for (const object of hidden) object.visible = true;
    }
    (overlay.material as ShaderMaterial).uniforms.occlusion!.value = pass.pdRenderTarget.texture;
    gl.setRenderTarget(null);
    const autoClear = gl.autoClear;
    gl.autoClear = false;
    overlay.render(gl);
    gl.autoClear = autoClear;
  }, 1);
  return null;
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
        onCreated={addStudio}
      >
        {/* The monitor only reports; nextQuality decides. The monitor's own flipflops counter counts every
            report, also a row of good ones, and would settle a fast phone below its full ratio. */}
        <PerformanceMonitor onDecline={() => report("down")} onIncline={() => report("up")} />
        <Backdrop />
        {/* The studio's panels light the metal through the environment map. These lamps give the parts that
            scatter light (the board, the plastics, the label) their light and shade. The main one stands to
            the front left, not where the key panel is: from there its glint on a top face would point straight
            at the usual camera and burn the brushed lid out to white. One more from the right, and one from
            under the bench for the views from below. */}
        <ambientLight intensity={0.3} />
        <directionalLight position={[-0.45, 0.7, 0.45]} intensity={1.5} />
        <directionalLight position={[0.5, 0.3, 0.25]} intensity={0.45} />
        <directionalLight position={[0.1, -0.5, 0.2]} intensity={1.1} />
        <Suspense fallback={null}>
          <StepPlayer {...props} />
        </Suspense>
        <BenchShadow />
        {occlusionOn(quality) && <Occlusion />}
        <CameraControls makeDefault minDistance={0.02} maxDistance={3} />
      </Canvas>
    </ViewerErrorBoundary>
  );
}
