// The studio the parts are lit by: a dim room with a few soft light panels, built in code and baked once into
// the scene's environment map. Metal has no colour of its own to show; it shows what is around it, and in an
// evenly lit room that is an even grey. Here it has a large soft key above, strips that draw lines on a mirror,
// and dark in between. No file is fetched.
import {
  AdditiveBlending,
  BackSide,
  BufferAttribute,
  Color,
  DataTexture,
  DoubleSide,
  LinearFilter,
  Mesh,
  MeshBasicMaterial,
  PlaneGeometry,
  Scene,
  SphereGeometry,
} from "three";
import type { Vec3 } from "../api/contracts";
import { paintRects, paneRects, radialPixels } from "./surface";

export interface Panel {
  name: string;
  /** The panel's centre in scene axes (metres, Y up, the bench at the origin); it faces the origin. */
  position: Vec3;
  width: number;
  height: number;
  /**
   * Radiance at the panel's middle. After the renderer's filmic curve about 0.6 is already a bright white on
   * screen, so the key, which the platter mirrors whole, stays near that.
   */
  power: number;
  /**
   * The share of a round panel, from its middle, that is at full power before it fades to its rim. A panel
   * divided into panes does not fade, and leaves this at 0.
   */
  core: number;
  /** 1 for a round soft panel; more for a square one divided into that many panes a side, as a window is. */
  panes: number;
}

const ROOM_RADIUS = 9;

/**
 * The light panels. Where they hang follows from where the manual's cameras look from: mostly the front right,
 * above. A top face then mirrors the sky up and behind to the left, about 35 degrees over the horizon, and a
 * view from straight above mirrors the sky overhead. The key covers both. It is divided into panes, as a
 * window is: the platter, a mirror, shows a pane's edge or a bar wherever the camera stands, which is what
 * tells the eye it is a mirror, and rougher metal blurs the same panes to an even glow. The strip under the
 * key draws one more line. Walls mirror what is low in front of them, so there are cards low on both sides,
 * and the board, seen from below, mirrors the bounce under the bench.
 */
export function studioPanels(): Panel[] {
  return [
    { name: "key", position: [-0.8, 3.55, -1.6], width: 5.8, height: 5.8, power: 0.9, core: 0, panes: 5 },
    { name: "strip", position: [-2.3, 1.9, -2.95], width: 4.2, height: 0.4, power: 1.6, core: 0.6, panes: 1 },
    { name: "rim", position: [3.2, 1.1, -2.4], width: 1, height: 2.8, power: 1.8, core: 0.4, panes: 1 },
    { name: "fill", position: [-3, 0.9, 3], width: 3, height: 2, power: 0.5, core: 0.2, panes: 1 },
    { name: "card_front", position: [-1.8, -2, 2.3], width: 3, height: 2.2, power: 0.7, core: 0.2, panes: 1 },
    { name: "card_back", position: [1.8, -2, -2.3], width: 3, height: 2.2, power: 0.5, core: 0.2, panes: 1 },
    { name: "bounce", position: [0.8, -3.2, 1.2], width: 4.4, height: 4.4, power: 0.6, core: 0.1, panes: 1 },
  ];
}

/**
 * The dark bar between two panes, as a share of the panel's width. The platter mirrors a patch of the key
 * about 1.3 m across. With five panes a side the bars are 1.2 m apart, so one always crosses that patch.
 */
const PANE_BAR = 0.06;

// Not lower: the shaded side of a tool's black handle mirrors only the walls, and with darker ones it is a hole.
const FLOOR_SHADE = 0.05;
const CEILING_SHADE = 0.14;

/** The radiance of the room's walls at a height from -1 (the floor) to 1 (the ceiling): dim, never black. */
export function roomShade(height: number): number {
  const t = (Math.min(1, Math.max(-1, height)) + 1) / 2;
  return FLOOR_SHADE + (CEILING_SHADE - FLOOR_SHADE) * t * t * (3 - 2 * t);
}

/**
 * A panel's face, white on black: a soft disc that falls off from its core to its rim, or a grid of panes.
 * The panel adds its light to the wall behind it, so its black adds nothing and its rim cannot show.
 */
function face(panel: Panel): DataTexture {
  const size = 128;
  const pixels =
    panel.panes > 1
      ? paintRects(size, size, [0, 0, 0], paneRects(panel.panes, PANE_BAR))
      : radialPixels(size, [255, 255, 255, 255], [0, 0, 0, 255], panel.core);
  const texture = new DataTexture(pixels, size, size);
  texture.magFilter = LinearFilter;
  texture.minFilter = LinearFilter;
  texture.needsUpdate = true;
  return texture;
}

export interface Studio {
  scene: Scene;
  dispose: () => void;
}

/** The room and its panels as a scene, for PMREMGenerator.fromScene. */
export function buildStudio(): Studio {
  const scene = new Scene();
  const owned: { dispose: () => void }[] = [];

  const shell = new SphereGeometry(ROOM_RADIUS, 32, 16);
  const heights = shell.getAttribute("position");
  const shades = new Float32Array(heights.count * 3);
  for (let index = 0; index < heights.count; index++) shades.fill(roomShade(heights.getY(index) / ROOM_RADIUS), index * 3, index * 3 + 3);
  shell.setAttribute("color", new BufferAttribute(shades, 3));
  const walls = new MeshBasicMaterial({ vertexColors: true, side: BackSide });
  scene.add(new Mesh(shell, walls));
  owned.push(shell, walls);

  for (const panel of studioPanels()) {
    const map = face(panel);
    const geometry = new PlaneGeometry(panel.width, panel.height);
    const material = new MeshBasicMaterial({
      map,
      color: new Color().setScalar(panel.power),
      side: DoubleSide,
      blending: AdditiveBlending,
      depthWrite: false,
    });
    const mesh = new Mesh(geometry, material);
    mesh.name = panel.name;
    mesh.position.set(...panel.position);
    mesh.lookAt(0, 0, 0);
    scene.add(mesh);
    owned.push(map, geometry, material);
  }
  return { scene, dispose: () => owned.forEach((each) => each.dispose()) };
}
