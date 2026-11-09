// THROWAWAY SPIKE: does a static GLB plus manifest.json give us a LEGO-style step viewer at runtime?
// Proves D2 (steps, ghosting, explode and camera computed in the viewer). The real viewer is rebuilt from
// the web-client spec. Manifest vectors are millimetres, Blender Z-up; glTF scenes are metres, Y-up.
import { CameraControls, Outlines, useGLTF } from "@react-three/drei";
import { Canvas, useFrame } from "@react-three/fiber";
import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

type Vec3 = [number, number, number];
interface Step {
  id: string;
  anim: { target: string; type: string; vector_mm?: Vec3; duration_s?: number };
  camera: string;
}
interface Manifest {
  glb_key: string;
  usdz_key: string | null;
  thumbnail_key: string | null;
  parts: { id: string; node_name: string; explode_vector: Vec3 }[];
  steps: Step[];
  cameras: Record<string, { position: Vec3; target: Vec3 }>;
}

const toYup = (v: Vec3, scale = 0.001) => new THREE.Vector3(v[0], v[2], -v[1]).multiplyScalar(scale);
const EXPLODE_METRES = 0.08;

interface Playback {
  step: number; // index of the step being shown, -1 before the first
  startedAt: number; // clock time when the current step started
  explode: number; // 0..1 slider
}

function Part({ node, manifest, playback, explodeVector }: {
  node: THREE.Mesh;
  manifest: Manifest;
  playback: { current: Playback };
  explodeVector: Vec3;
}) {
  const ref = useRef<THREE.Mesh>(null);
  const home = useMemo(() => node.position.clone(), [node]);
  const material = useMemo(() => {
    const m = (node.material as THREE.MeshStandardMaterial).clone();
    m.transparent = true;
    return m;
  }, [node]);
  useEffect(() => () => material.dispose(), [material]);
  const [moving, setMoving] = useState(false);

  useFrame(({ clock }) => {
    const mesh = ref.current;
    if (!mesh) return;
    if (Number.isNaN(playback.current.startedAt)) playback.current.startedAt = clock.elapsedTime;
    const { step, startedAt, explode } = playback.current;
    const offset = new THREE.Vector3();
    let removedEarlier = false;
    let isMoving = false;
    manifest.steps.forEach((s, i) => {
      if (s.anim.target !== node.name || !s.anim.vector_mm) return;
      const full = toYup(s.anim.vector_mm);
      if (i < step) {
        offset.add(full); // completed: hold at the end pose (snap to k-1)
        removedEarlier = true;
      } else if (i === step) {
        const t = Math.min(1, (clock.elapsedTime - startedAt) / (s.anim.duration_s ?? 2));
        const eased = t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2;
        offset.add(full.multiplyScalar(eased));
        isMoving = true;
      }
    });
    offset.add(toYup(explodeVector, 1).multiplyScalar(EXPLODE_METRES * explode));
    mesh.position.copy(home).add(offset);
    const opacity = removedEarlier ? 0.3 : 1;
    material.opacity = opacity;
    material.depthWrite = opacity === 1;
    mesh.renderOrder = opacity === 1 ? 0 : 1;
    if (isMoving !== moving) setMoving(isMoving);
  });

  return (
    <mesh ref={ref} name={node.name} geometry={node.geometry} material={material}
      rotation={node.rotation} scale={node.scale} position={home}>
      {moving && <Outlines thickness={4} color="#ff9f1a" />}
    </mesh>
  );
}

function Model({ manifest, playback }: { manifest: Manifest; playback: { current: Playback } }) {
  const { nodes } = useGLTF(`/${manifest.glb_key}`);
  const missing = manifest.parts.filter((p) => !nodes[p.node_name]);
  if (missing.length) console.error("manifest parts missing from GLB:", missing.map((p) => p.id));
  return (
    <>
      {manifest.parts
        .filter((p) => nodes[p.node_name])
        .map((p) => (
          <Part key={p.id} node={nodes[p.node_name] as THREE.Mesh} manifest={manifest}
            playback={playback} explodeVector={p.explode_vector} />
        ))}
    </>
  );
}

export default function App() {
  const [manifest, setManifest] = useState<Manifest | null>(null);
  const [step, setStep] = useState(-1);
  const [explode, setExplode] = useState(0);
  const playback = useRef<Playback>({ step: -1, startedAt: 0, explode: 0 });
  const camera = useRef<CameraControls>(null);
  const clock = useRef<THREE.Clock | null>(null);

  useEffect(() => {
    fetch("/manifest.json").then((r) => r.json()).then(setManifest);
  }, []);

  useEffect(() => {
    playback.current.explode = explode;
  }, [explode]);

  const play = (i: number) => {
    if (!manifest) return;
    setStep(i);
    playback.current.step = i;
    // Before the canvas exists there is no clock; NaN makes Part start the clip on its first frame instead
    // of treating the step as long finished.
    playback.current.startedAt = clock.current?.elapsedTime ?? Number.NaN;
    const preset = manifest.cameras[manifest.steps[i].camera];
    if (preset && camera.current) {
      const p = toYup(preset.position);
      const t = toYup(preset.target);
      camera.current.setLookAt(p.x, p.y, p.z, t.x, t.y, t.z, true);
    }
  };

  if (!manifest) return <p className="loading">Loading manifest…</p>;

  return (
    <div className="app">
      <Canvas camera={{ position: [0.2, 0.18, 0.24], fov: 40, near: 0.001, far: 10 }}
        onCreated={(state) => {
          clock.current = state.clock;
          // Metallic parts render black without an environment map; RoomEnvironment needs no network fetch.
          const pmrem = new THREE.PMREMGenerator(state.gl);
          const room = new RoomEnvironment();
          state.scene.environment = pmrem.fromScene(room, 0.04).texture;
          room.dispose(); // the baked env texture stays; the source scene and generator are not needed again
          pmrem.dispose();
        }}>
        <color attach="background" args={["#14161a"]} />
        <ambientLight intensity={0.6} />
        <directionalLight position={[0.3, 0.5, 0.2]} intensity={2.2} />
        <directionalLight position={[-0.3, -0.2, -0.3]} intensity={0.6} />
        <Suspense fallback={null}>
          <Model manifest={manifest} playback={playback} />
        </Suspense>
        <CameraControls ref={camera} makeDefault />
      </Canvas>

      <aside className="sheet">
        <h1>Teardown</h1>
        <ol>
          {manifest.steps.map((s, i) => (
            <li key={s.id}>
              <button className={i === step ? "active" : ""} onClick={() => play(i)}>
                {s.id.replace("_", " ")}: {s.anim.target.replace(/_/g, " ")}
              </button>
            </li>
          ))}
        </ol>
        <label>
          Explode
          <input type="range" min={0} max={1} step={0.01} value={explode}
            onChange={(e) => setExplode(Number(e.target.value))} />
        </label>
        {manifest.usdz_key && manifest.thumbnail_key && (
          <a rel="ar" href={`/${manifest.usdz_key}`} className="ar">
            <img src={`/${manifest.thumbnail_key}`} alt="View the exploded drive in AR" />
          </a>
        )}
      </aside>
    </div>
  );
}
