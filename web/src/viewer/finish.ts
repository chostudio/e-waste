// Puts the finishes of look.ts on a loaded rig: each part's material copies get their finish's values, and the
// surfaces that carry a texture (brushed metal, the cast body, the label, the board) get one made in code. The
// model's parts have no texture coordinates, so a part that needs them gets its own copy of the geometry with
// box-mapped ones.
import {
  type BufferGeometry,
  BufferAttribute,
  Color,
  DataTexture,
  type InterleavedBufferAttribute,
  LinearFilter,
  LinearMipmapLinearFilter,
  type Material,
  type MeshStandardMaterial,
  RepeatWrapping,
  SRGBColorSpace,
} from "three";
import type { Vec3 } from "../api/contracts";
import { type Finish, finishFor, type Rgb } from "./look";
import type { Picture, Rig } from "./rig";
import { boardRects, boxUv, grainLevels, labelBars, paintRects, type Rect, type Rgb8 } from "./surface";

/** Sharp at a slant: the lid is mostly seen at one. The renderer caps this at what the device can do. */
const ANISOTROPY = 8;

function finished(texture: DataTexture, repeats: boolean): DataTexture {
  if (repeats) texture.wrapS = texture.wrapT = RepeatWrapping;
  texture.generateMipmaps = true;
  texture.minFilter = LinearMipmapLinearFilter;
  texture.magFilter = LinearFilter;
  texture.anisotropy = ANISOTROPY;
  texture.needsUpdate = true;
  return texture;
}

/**
 * A roughness map from grey levels: three.js multiplies the material's roughness by the green channel, so
 * `floor` is the share of it left where the grain is deepest.
 */
function roughnessMap(size: number, level: (index: number) => number, floor: number): DataTexture {
  const pixels = new Uint8Array(size * size * 4);
  for (let index = 0; index < size * size; index++) {
    pixels.fill(Math.round(255 * (floor + (1 - floor) * (level(index) / 255))), index * 4, index * 4 + 3);
    pixels[index * 4 + 3] = 255;
  }
  return finished(new DataTexture(pixels, size, size), true);
}

/** Fine streaks, with broader bands under them: at the size a phone draws the lid, the fine ones alone blur out. */
function brushedMap(): DataTexture {
  const size = 256;
  const fine = grainLevels(size, 96, 3);
  const broad = grainLevels(size / 2, 60, 11);
  const bandOf = (index: number) => broad[(Math.floor(index / size) >> 1) * (size / 2) + ((index % size) >> 1)]!;
  return roughnessMap(size, (index) => 0.65 * fine[index]! + 0.35 * bandOf(index), 0.55);
}

function castMap(): DataTexture {
  const size = 128;
  const grain = grainLevels(size, 2, 5);
  return roughnessMap(size, (index) => grain[index]!, 0.8);
}

const toRgb8 = (color: Rgb): Rgb8 => {
  const srgb = new Color().setRGB(...color).getRGB({ r: 0, g: 0, b: 0 }, SRGBColorSpace);
  return [Math.round(srgb.r * 255), Math.round(srgb.g * 255), Math.round(srgb.b * 255)];
};

function picture(width: number, height: number, background: Rgb, rects: Rect[]): DataTexture {
  const texture = new DataTexture(paintRects(width, height, toRgb8(background), rects), width, height);
  texture.colorSpace = SRGBColorSpace;
  return finished(texture, false);
}

/** How long one repeat of a tiled texture is on the part, in metres along the part's own axes. */
const TILE_M: Record<"brushed" | "cast", Vec3> = {
  // Long along x, the long side of a drive's lid, so the streaks run along it.
  brushed: [0.2, 0.085, 0.085],
  // Fine: a grain to find in a close view, not a pattern over the whole body.
  cast: [0.02, 0.02, 0.02],
};

/** The attribute's vectors as plain numbers, whatever way the file packs them (interleaved, as short integers). */
function flat(attribute: BufferAttribute | InterleavedBufferAttribute): Float32Array {
  const values = new Float32Array(attribute.count * 3);
  for (let index = 0; index < attribute.count; index++) {
    values[index * 3] = attribute.getX(index);
    values[index * 3 + 1] = attribute.getY(index);
    values[index * 3 + 2] = attribute.getZ(index);
  }
  return values;
}

/** A copy of the geometry with box-mapped texture coordinates: tiled, or fitted once to the part's own box. */
function withUv(geometry: BufferGeometry, tile: Vec3 | null): BufferGeometry | null {
  const positions = geometry.getAttribute("position");
  const normals = geometry.getAttribute("normal");
  if (!positions || !normals) return null;
  const copy = geometry.clone();
  let origin: Vec3 = [0, 0, 0];
  let size = tile;
  if (!size) {
    copy.computeBoundingBox();
    const box = copy.boundingBox!;
    origin = [box.min.x, box.min.y, box.min.z];
    size = [box.max.x - box.min.x, box.max.y - box.min.y, box.max.z - box.min.z];
  }
  copy.setAttribute("uv", new BufferAttribute(boxUv(flat(positions), flat(normals), origin, size), 2));
  return copy;
}

const isStandard = (material: Material): material is MeshStandardMaterial =>
  (material as MeshStandardMaterial).isMeshStandardMaterial === true;

/**
 * Dress every part of the rig. Returns what frees the textures and geometry copies made here; the materials
 * are the rig's own copies and go with it.
 */
export function dressRig(rig: Rig): () => void {
  const owned: { dispose: () => void }[] = [];
  const maps = new Map<string, DataTexture>();
  const once = (key: string, make: () => DataTexture) => {
    if (!maps.has(key)) {
      maps.set(key, make());
      owned.push(maps.get(key)!);
    }
    return maps.get(key)!;
  };

  const apply = (material: MeshStandardMaterial, finish: Finish) => {
    material.color.setRGB(...finish.color);
    material.metalness = finish.metalness;
    material.roughness = finish.roughness;
    material.envMapIntensity = finish.reflection;
    if (finish.surface === "brushed") material.roughnessMap = once("brushed", brushedMap);
    if (finish.surface === "cast") material.roughnessMap = once("cast", castMap);
    if (finish.surface === "label" || finish.surface === "board") {
      // The picture carries the colour, with the finish's own as its ground.
      material.map =
        finish.surface === "label"
          ? once("label", () => picture(512, 384, finish.color, labelBars()))
          : once("board", () => picture(768, 540, finish.color, boardRects()));
      material.userData.picture = { map: material.map, plain: new Color().setRGB(...finish.color) } satisfies Picture;
      material.color.setRGB(1, 1, 1);
    }
    material.needsUpdate = true;
  };

  for (const part of rig.parts.values()) {
    for (const mesh of part.meshes) {
      for (const material of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
        const finish = isStandard(material) ? finishFor(material.name, part.id) : null;
        if (!finish || !isStandard(material)) continue;
        // The first textured material of a mesh decides how its one set of coordinates is laid out.
        if (finish.surface !== "plain" && !mesh.geometry.getAttribute("uv")) {
          const tile = finish.surface === "brushed" || finish.surface === "cast" ? TILE_M[finish.surface] : null;
          const copy = withUv(mesh.geometry, tile);
          if (copy) {
            mesh.geometry = copy;
            owned.push(copy);
          }
        }
        // Without coordinates a texture would be one texel's colour all over: keep the plain finish then.
        apply(material, mesh.geometry.getAttribute("uv") ? finish : { ...finish, surface: "plain" });
      }
    }
  }
  return () => owned.forEach((each) => each.dispose());
}
