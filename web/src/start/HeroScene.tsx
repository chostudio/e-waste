// The start screen's live drive: the film's hand-modelled hard drive under the manual's own studio light. It
// sits closed for a moment, opens part by part, turns once and stops. Drag turns it; the Explode button on the
// page (StartScreen) closes and opens it. Loaded lazily, and only on wide screens with a mouse (StartScreen).
import { CameraControls, CameraControlsImpl, ContactShadows, Html, useGLTF } from "@react-three/drei";
import { Canvas, createPortal, useFrame, useThree } from "@react-three/fiber";
import { Fragment, useEffect, useMemo, useRef } from "react";
import { type Group, MathUtils, type Object3D } from "three";
import { addStudio } from "../viewer/Viewer";
import {
  groupLiftMm,
  HERO_TAGS,
  INTRO_END_S,
  introAt,
  partIdOf,
  partLiftMm,
  restY,
  SPIN_RAD_PER_S,
  SPIN_S,
  TAG_FROM,
} from "./hero";

export const HERO_URL = "/hero/drive.glb";
useGLTF.preload(HERO_URL, false, true);

const MM = 0.001;
/** How fast a part follows the Explode button: the damping rate per second. */
const FOLLOW = 6;
/** Steps longer than this (a tab in the background) are cut, so nothing jumps. */
const MAX_FRAME_S = 1 / 20;
/** Where the camera starts and what it looks at, in metres; the drive is 147 x 102 mm and opens to 90 mm high. */
const CAMERA_AT: [number, number, number] = [-0.22, 0.21, 0.32];
const LOOK_AT: [number, number, number] = [0, 0.045, 0];

export interface HeroSceneProps {
  /** null while the intro plays; then the opening the page asks for: 1 open, 0 closed. */
  target: 0 | 1 | null;
  /** Show the drive open and still: no intro, no turn. */
  still: boolean;
  /** The model has loaded and its first frame is drawn. */
  onReady: () => void;
  /** The intro is over, so the Explode button may take over. */
  onIntroEnd: () => void;
  /** The GPU dropped the canvas: the page shows its drawing instead. */
  onLost: () => void;
}

function Drive({ target, still, onReady, onIntroEnd }: Omit<HeroSceneProps, "onLost">) {
  const { scene } = useGLTF(HERO_URL, false, true);
  const group = useRef<Group>(null);
  const parts = useMemo(() => {
    const found: { node: Object3D; id: string; base: number; opening: number }[] = [];
    for (const node of scene.children) found.push({ node, id: partIdOf(node.name), base: restY(node), opening: 0 });
    return found;
  }, [scene]);
  const tags = useRef<Record<string, HTMLSpanElement | null>>({});
  const clock = useRef(0);
  const ready = useRef(false);
  const ended = useRef(false);
  const invalidate = useThree((state) => state.invalidate);
  useEffect(() => invalidate(), [target, invalidate]);

  useFrame((_, delta) => {
    const step = Math.min(delta, MAX_FRAME_S);
    clock.current += step;
    let moving = false;
    for (const part of parts) {
      let next: number;
      if (still) next = 1;
      else if (target === null) next = introAt(part.id, clock.current);
      else next = MathUtils.damp(part.opening, target, FOLLOW, step);
      const intro = target === null && !still && clock.current < INTRO_END_S;
      if (Math.abs(next - part.opening) > 1e-4 || intro) moving = true;
      part.opening = next;
      part.node.position.y = part.base + partLiftMm(part.id, next) * MM;
      const tag = tags.current[part.id];
      if (tag) tag.classList.toggle("hero-tag-on", next >= TAG_FROM);
    }
    const board = parts.find((part) => part.id === "pcb");
    if (group.current) group.current.position.y = groupLiftMm(board ? board.opening : 0) * MM;
    if (!ready.current) {
      ready.current = true;
      onReady();
    }
    if (!ended.current && (still || clock.current >= INTRO_END_S)) {
      ended.current = true;
      onIntroEnd();
    }
    if (moving) invalidate();
  });

  return (
    <group ref={group}>
      <primitive object={scene} />
      {HERO_TAGS.map((tag) => {
        const part = parts.find((p) => p.id === tag.id);
        if (!part) return null;
        // A child of the part's node, so the tag rises with it. Screen-space text: sharp, and never under 14 px.
        return (
          <Fragment key={tag.id}>
            {createPortal(
              <Html position={[tag.at[0] * MM, tag.at[1] * MM, tag.at[2] * MM]} center zIndexRange={[20, 0]}>
                <span
                  className="hero-tag"
                  ref={(el) => {
                    tags.current[tag.id] = el;
                  }}
                >
                  <span className="hero-tag-letter">{tag.letter}</span> {tag.name}
                </span>
              </Html>,
              part.node,
            )}
          </Fragment>
        );
      })}
    </group>
  );
}

/** One slow turn after the intro, stopped for good by the first drag. */
function Turn({ still }: { still: boolean }) {
  const controls = useThree((state) => state.controls) as CameraControlsImpl | null;
  const invalidate = useThree((state) => state.invalidate);
  const turned = useRef(0);
  const stopped = useRef(still);
  useEffect(() => {
    if (!controls) return;
    // A three-quarter view from the front left and above, on the middle of the open drive.
    void controls.setLookAt(...CAMERA_AT, ...LOOK_AT, false);
    const stop = () => {
      stopped.current = true;
    };
    controls.addEventListener("controlstart", stop);
    return () => controls.removeEventListener("controlstart", stop);
  }, [controls]);
  useFrame((_, delta) => {
    if (!controls || stopped.current) return;
    const step = Math.min(delta, MAX_FRAME_S);
    turned.current += step;
    if (turned.current > SPIN_S + INTRO_END_S) {
      stopped.current = true;
      return;
    }
    if (turned.current > INTRO_END_S * 0.6) void controls.rotate(step * SPIN_RAD_PER_S, 0, true);
    invalidate();
  });
  return null;
}

const { ACTION } = CameraControlsImpl;

export default function HeroScene({ target, still, onReady, onIntroEnd, onLost }: HeroSceneProps) {
  return (
    <Canvas
      frameloop="demand"
      dpr={[1, 2]}
      camera={{ fov: 30, near: 0.01, far: 5, position: CAMERA_AT }}
      onCreated={(state) => {
        addStudio(state);
        state.gl.domElement.addEventListener("webglcontextlost", (event) => {
          event.preventDefault();
          onLost();
        });
      }}
    >
      {/* The manual's lamps (Viewer.tsx), for the parts that scatter light. */}
      <ambientLight intensity={0.3} />
      <directionalLight position={[-0.45, 0.7, 0.45]} intensity={1.5} />
      <directionalLight position={[0.5, 0.3, 0.25]} intensity={0.45} />
      <directionalLight position={[0.1, -0.5, 0.2]} intensity={1.1} />
      <Drive target={target} still={still} onReady={onReady} onIntroEnd={onIntroEnd} />
      <ContactShadows position={[0, 0, 0]} scale={0.5} far={0.12} blur={2.6} opacity={0.65} resolution={512} />
      {/* Drag turns the drive. The wheel scrolls the page, never the camera. */}
      <CameraControls
        makeDefault
        mouseButtons={{ left: ACTION.ROTATE, middle: ACTION.NONE, right: ACTION.NONE, wheel: ACTION.NONE }}
        minPolarAngle={0.2}
        maxPolarAngle={1.35}
        minDistance={0.15}
        maxDistance={0.6}
      />
      <Turn still={still} />
    </Canvas>
  );
}
