// The 3D map of the frame atlas: every frame a small picture (or a dot) at its place on a faint blueprint grid,
// the path of the clip being played with the stretch already travelled drawn bright, the links from our frames to
// their nearest real frame, and lines to the neighbours of the frame in focus. One draw call for all pictures: a
// points shader reads each tile from up to five sprite sheets, fades far frames into the paper, and on load lets
// the frames appear in the order they were filmed.
import { Html, Line, OrbitControls } from "@react-three/drei";
import { Canvas, type ThreeEvent, useFrame, useLoader, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";
import { ACCENT, BACKGROUND, channels } from "../theme";
import { type Atlas, bridges, declutter, type Source, sourcePath, stageColour, tileOf } from "./model";

export type Mode = "a" | "b";

export interface SceneState {
  mode: Mode;
  /** The frames the timeline plays, in time order (indices into atlas.frames). */
  path: number[];
  /** How far along `path` the timeline is. */
  step: number;
  selected: number | null;
  playing: boolean;
  showFilm: boolean;
  showPath: boolean;
  showLinks: boolean;
  thumbs: boolean;
  focus: string | null;
}

// Per-point state the shader reads: how big and how bright a frame is drawn.
const NORMAL = 0;
const DIM = 1;
const NEIGHBOUR = 2;
const SELECTED = 3;
const PLAYHEAD = 4;
const HIDDEN = 5;

const KIND: Record<Source, number> = { r: 0, f: 1, t: 2 };
const SHEETS = 5;
const FOV = 40;
const SIZE = 0.065; // a picture's width in map units; build.py keeps frames at least 0.045 apart
const REVEAL = 2.4; // seconds for all frames to appear on load
const GOOD = "#17703c"; // --good
const BAD = "#b3203a"; // --bad
const INK = "#0f0e12"; // --text, for lines over the light paper
const PAPER_LINE = "#d6d6d3"; // a faint rule on the light paper

const VERTEX = /* glsl */ `
attribute vec2 aCell;
attribute float aSheet;
attribute vec3 aColor;
attribute float aState;
attribute float aKind;
attribute float aOrder;
uniform float uSize;
uniform float uScale;
uniform float uReveal;
varying vec2 vCell;
varying float vSheet;
varying vec3 vColor;
varying float vState;
varying float vKind;
varying float vFade;
void main() {
  vCell = aCell; vSheet = aSheet; vColor = aColor; vState = aState; vKind = aKind;
  float grow = clamp((uReveal - aOrder) * 12.0, 0.0, 1.0);
  if (aState > 4.5 || grow <= 0.0) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); gl_PointSize = 0.0; return; }
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  float boost = aState > 3.5 ? 2.8 : aState > 2.5 ? 2.3 : aState > 1.5 ? 1.4 : aState > 0.5 ? 0.85 : 1.0;
  gl_PointSize = clamp(uSize * boost * grow * uScale / -mv.z, 2.0, 240.0);
  gl_Position = projectionMatrix * mv;
  if (aState > 1.5) gl_Position.z -= 0.05 * gl_Position.w;
  vFade = aState > 1.5 ? 0.0 : clamp((-mv.z - 2.2) / 3.5, 0.0, 0.55);
}`;

const FRAGMENT = /* glsl */ `
uniform sampler2D uS0;
uniform sampler2D uS1;
uniform sampler2D uS2;
uniform sampler2D uS3;
uniform sampler2D uS4;
uniform vec2 uTile;
uniform float uThumbs;
uniform vec3 uBg;
uniform vec3 uAccent;
varying vec2 vCell;
varying float vSheet;
varying vec3 vColor;
varying float vState;
varying float vKind;
varying float vFade;
vec4 sheet(vec2 uv) {
  if (vSheet < 0.5) return texture2D(uS0, uv);
  if (vSheet < 1.5) return texture2D(uS1, uv);
  if (vSheet < 2.5) return texture2D(uS2, uv);
  if (vSheet < 3.5) return texture2D(uS3, uv);
  return texture2D(uS4, uv);
}
void main() {
  vec2 c = gl_PointCoord;
  bool marked = vState > 2.5;
  bool ours = vKind > 0.5;
  vec3 edge = marked ? uAccent : vColor;
  float dim = vState > 0.5 && vState < 1.5 ? 0.8 : vFade;
  if (uThumbs < 0.5 && !marked) {
    if (ours) { if (max(abs(c.x - 0.5), abs(c.y - 0.5)) > 0.28) discard; }
    else if (length(c - 0.5) > 0.33) discard;
    gl_FragColor = vec4(mix(edge, uBg, dim), 1.0);
    return;
  }
  float h = 0.5625;
  float y0 = 0.5 - h * 0.5;
  if (c.y < y0 || c.y > 1.0 - y0) discard;
  vec2 l = vec2(c.x, (c.y - y0) / h);
  float e = min(min(l.x, 1.0 - l.x), min(l.y, 1.0 - l.y) * h);
  float border = marked ? 0.05 : ours ? 0.045 : 0.028;
  vec3 col;
  if (e < border) {
    col = edge;
    if (ours && !marked && e < border * 0.45) col = vec3(0.95, 0.97, 1.0);
  } else {
    vec2 uv = vec2((vCell.x + l.x) / uTile.x, 1.0 - (vCell.y + l.y) / uTile.y);
    col = sheet(uv).rgb;
  }
  gl_FragColor = vec4(mix(col, uBg, dim), 1.0);
}`;

function rgb(hex: string): THREE.Vector3 {
  const [r, g, b] = channels(hex);
  return new THREE.Vector3(r / 255, g / 255, b / 255);
}

function stateOf(atlas: Atlas, k: number, s: SceneState, near: Set<number>, playhead: number | null): number {
  const f = atlas.frames[k];
  if (f.s === "f" && !s.showFilm) return HIDDEN;
  if (k === s.selected) return SELECTED;
  if (k === playhead && s.selected === null) return PLAYHEAD;
  if (near.has(k)) return NEIGHBOUR;
  if (s.focus !== null && f.st !== s.focus) return DIM;
  if (s.selected !== null) return DIM;
  if (s.mode === "a" && f.s !== "r") return DIM;
  return NORMAL;
}

/** Each frame's place in the order of filming, 0..1 within its own source: the reveal follows the clips. */
function revealOrder(atlas: Atlas): Float32Array {
  const order = new Float32Array(atlas.frames.length);
  for (const s of ["r", "f", "t"] as Source[]) {
    const path = sourcePath(atlas.frames, s);
    path.forEach((k, n) => {
      order[k] = path.length > 1 ? (n / (path.length - 1)) * 0.92 : 0;
    });
  }
  return order;
}

function Frames({ atlas, state, onPick }: { atlas: Atlas; state: SceneState; onPick: (k: number | null) => void }) {
  const urls = useMemo(
    () => Array.from({ length: SHEETS }, (_, n) => `/atlas/sheet-${Math.min(n, atlas.sheets - 1)}.webp`),
    [atlas.sheets],
  );
  const sheets = useLoader(THREE.TextureLoader, urls);
  const { size, viewport, raycaster } = useThree();
  raycaster.params.Points = { threshold: 0.03 };

  const geometry = useMemo(() => {
    const n = atlas.frames.length;
    const pos = new Float32Array(n * 3);
    const cell = new Float32Array(n * 2);
    const sheet = new Float32Array(n);
    const colour = new Float32Array(n * 3);
    const kind = new Float32Array(n);
    atlas.frames.forEach((f, k) => {
      pos.set(f.p, k * 3);
      const t = tileOf(k, atlas.tile);
      cell.set([t.col, t.row], k * 2);
      sheet[k] = t.sheet;
      const c = rgb(stageColour(f.st));
      colour.set([c.x, c.y, c.z], k * 3);
      kind[k] = KIND[f.s];
    });
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    g.setAttribute("aCell", new THREE.BufferAttribute(cell, 2));
    g.setAttribute("aSheet", new THREE.BufferAttribute(sheet, 1));
    g.setAttribute("aColor", new THREE.BufferAttribute(colour, 3));
    g.setAttribute("aKind", new THREE.BufferAttribute(kind, 1));
    g.setAttribute("aOrder", new THREE.BufferAttribute(revealOrder(atlas), 1));
    g.setAttribute("aState", new THREE.BufferAttribute(new Float32Array(n), 1));
    g.computeBoundingSphere();
    return g;
  }, [atlas]);

  const material = useMemo(() => {
    for (const t of sheets) {
      t.colorSpace = THREE.NoColorSpace;
      t.generateMipmaps = true;
      t.minFilter = THREE.LinearMipmapLinearFilter;
      t.anisotropy = 4;
    }
    return new THREE.ShaderMaterial({
      vertexShader: VERTEX,
      fragmentShader: FRAGMENT,
      uniforms: {
        ...Object.fromEntries(sheets.map((t, n) => [`uS${n}`, { value: t }])),
        uTile: { value: new THREE.Vector2(atlas.tile[2], atlas.tile[3]) },
        uSize: { value: SIZE },
        uScale: { value: 1 },
        uReveal: { value: 0 },
        uThumbs: { value: 1 },
        uBg: { value: rgb(BACKGROUND) },
        uAccent: { value: rgb(ACCENT) },
      },
      toneMapped: false,
    });
  }, [sheets, atlas.tile]);

  useEffect(() => () => geometry.dispose(), [geometry]);
  useEffect(() => () => material.dispose(), [material]);

  const reduced = useMemo(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches, []);
  useFrame((_, dt) => {
    const u = material.uniforms.uReveal;
    if (u.value < 1.1) u.value = reduced ? 1.1 : Math.min(1.1, u.value + dt / REVEAL);
  });

  useEffect(() => {
    material.uniforms.uScale.value = (size.height * viewport.dpr) / (2 * Math.tan((FOV * Math.PI) / 360));
  }, [material, size.height, viewport.dpr]);

  useEffect(() => {
    material.uniforms.uThumbs.value = state.thumbs ? 1 : 0;
  }, [material, state.thumbs]);

  useEffect(() => {
    const near = new Set(state.selected !== null ? atlas.frames[state.selected].nb : []);
    const playhead = state.path[state.step] ?? null;
    const attr = geometry.getAttribute("aState") as THREE.BufferAttribute;
    for (let k = 0; k < atlas.frames.length; k++) attr.setX(k, stateOf(atlas, k, state, near, playhead));
    attr.needsUpdate = true;
  }, [atlas, geometry, state]);

  function pick(event: ThreeEvent<PointerEvent>) {
    event.stopPropagation();
    const hits = event.intersections
      .filter((h) => h.index !== undefined && (state.showFilm || atlas.frames[h.index].s !== "f"))
      .sort((a, b) => (a.distanceToRay ?? 0) - (b.distanceToRay ?? 0));
    onPick(hits[0]?.index ?? null);
  }

  return <points geometry={geometry} material={material} onPointerDown={pick} />;
}

function Links({ atlas, source, faint }: { atlas: Atlas; source: Source; faint: boolean }) {
  const geometry = useMemo(() => {
    const pos: number[] = [];
    const col: number[] = [];
    const good = rgb(GOOD);
    const bad = rgb(BAD);
    for (const b of bridges(atlas.frames, source)) {
      pos.push(...atlas.frames[b.from].p, ...atlas.frames[b.to].p);
      const c = b.same ? good : bad;
      col.push(c.x, c.y, c.z, c.x, c.y, c.z);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
    return g;
  }, [atlas, source]);
  useEffect(() => () => geometry.dispose(), [geometry]);
  return (
    <lineSegments geometry={geometry}>
      <lineBasicMaterial vertexColors transparent opacity={faint ? 0.18 : 0.7} toneMapped={false} />
    </lineSegments>
  );
}

function Paths({ atlas, state }: { atlas: Atlas; state: SceneState }) {
  const all = useMemo(() => state.path.map((k) => atlas.frames[k].p), [atlas, state.path]);
  const travelled = all.slice(0, state.step + 1);
  const quiet = state.selected !== null;
  const near = useMemo(() => {
    if (state.selected === null) return null;
    const from = atlas.frames[state.selected].p;
    return atlas.frames[state.selected].nb.flatMap((j) => [from, atlas.frames[j].p]);
  }, [atlas, state.selected]);

  return (
    <>
      {state.showPath && all.length > 1 && (
        <Line points={all} color={INK} lineWidth={1} transparent opacity={quiet ? 0.12 : 0.28} />
      )}
      {state.showPath && travelled.length > 1 && (
        <Line points={travelled} color={ACCENT} lineWidth={2.2} transparent opacity={quiet ? 0.35 : 0.95} />
      )}
      {state.showLinks && state.mode === "b" && <Links atlas={atlas} source="t" faint={quiet} />}
      {state.showLinks && state.showFilm && <Links atlas={atlas} source="f" faint />}
      {near && <Line points={near} segments color={INK} lineWidth={1.2} transparent opacity={0.9} />}
    </>
  );
}

function Labels({ atlas, state, current }: { atlas: Atlas; state: SceneState; current: string | null }) {
  // A stage whose frames are all hidden (the clock build, without our film's close-ups) gets no label, and does not
  // push the shown labels away from their islands.
  const shown = useMemo(
    () => new Set(atlas.frames.filter((f) => f.s !== "f" || state.showFilm).map((f) => f.st)),
    [atlas, state.showFilm],
  );
  const at = useMemo(
    () => declutter(Object.fromEntries(Object.entries(atlas.labels).filter(([id]) => shown.has(id))), 0.12),
    [atlas.labels, shown],
  );
  const focus = state.focus;
  return (
    <>
      {atlas.stages.map((s) => {
        const p = at[s.id];
        if (!p || !shown.has(s.id)) return null;
        const lit = focus === null ? current === null || current === s.id : focus === s.id;
        return (
          <Html key={s.id} position={[p[0], p[1] + 0.14, p[2]]} center zIndexRange={[10, 0]}>
            <span
              className={`atlas-label${current === s.id ? " now" : ""}`}
              style={{ borderColor: stageColour(s.id), opacity: lit ? 1 : 0.4 }}
            >
              {s.name}
            </span>
          </Html>
        );
      })}
    </>
  );
}

/** A faint blueprint grid under the map, for depth. */
function Paper() {
  const grid = useMemo(() => {
    const g = new THREE.GridHelper(4.4, 22, PAPER_LINE, PAPER_LINE);
    const m = g.material as THREE.Material;
    m.transparent = true;
    m.opacity = 0.45;
    g.position.y = -0.95;
    return g;
  }, []);
  useEffect(() => () => grid.dispose(), [grid]);
  return <primitive object={grid} />;
}

/**
 * Sets the camera's distance so the whole map fits the canvas, wide or tall: the map is about 2.2 units wide (x)
 * and 2 high (y; build.py scales x to -1..1, and y runs to about ±0.9 plus the labels). Runs when the canvas changes
 * shape, not on every render, so a zoom by hand stays. A canvas not laid out yet measures 0 wide: fitting to that
 * gives an infinite distance, which setLength turns into a camera at NaN for good, so it waits for a real size.
 */
function Fit() {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  const width = useThree((s) => s.size.width);
  const height = useThree((s) => s.size.height);
  useEffect(() => {
    if (width < 1 || height < 1) return;
    const half = Math.tan((FOV * Math.PI) / 360);
    const distance = Math.max(1.15 / (half * (width / height)), 1.05 / half) + 0.4;
    camera.position.setLength(distance);
    camera.updateProjectionMatrix();
  }, [camera, width, height]);
  return null;
}

/** Eases the orbit's centre toward the playing or picked frame, so the camera drifts along the clip. */
function Follow({ atlas, state }: { atlas: Atlas; state: SceneState }) {
  const controls = useThree((s) => s.controls) as OrbitControlsImpl | null;
  const goal = useRef(new THREE.Vector3());
  useFrame(() => {
    if (!controls) return;
    const playhead = state.path[state.step];
    if (state.selected !== null) goal.current.fromArray(atlas.frames[state.selected].p).multiplyScalar(0.45);
    else if (state.playing && playhead !== undefined) goal.current.fromArray(atlas.frames[playhead].p).multiplyScalar(0.5);
    else return;
    controls.target.lerp(goal.current, 0.035);
    controls.update();
  });
  return null;
}

export function AtlasScene({
  atlas,
  state,
  onPick,
}: {
  atlas: Atlas;
  state: SceneState;
  onPick: (k: number | null) => void;
}) {
  const playhead = state.path[state.step];
  const current = state.playing && playhead !== undefined ? atlas.frames[playhead].st : null;
  return (
    <Canvas
      camera={{ position: [0, 0.55, 3.0], fov: FOV, near: 0.05, far: 50 }}
      dpr={[1, 2]}
      onPointerMissed={() => onPick(null)}
      gl={{ antialias: true }}
    >
      <color attach="background" args={[BACKGROUND]} />
      <Paper />
      <Frames atlas={atlas} state={state} onPick={onPick} />
      <Paths atlas={atlas} state={state} />
      <Labels atlas={atlas} state={state} current={current} />
      <OrbitControls
        makeDefault
        enableDamping
        autoRotate={!state.playing && state.selected === null}
        autoRotateSpeed={0.3}
        minDistance={0.6}
        maxDistance={6}
      />
      <Follow atlas={atlas} state={state} />
      <Fit />
    </Canvas>
  );
}
