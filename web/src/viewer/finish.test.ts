import { BoxGeometry, Group, Mesh, MeshBasicMaterial, MeshStandardMaterial } from "three";
import { describe, expect, it } from "vitest";
import type { ModelManifest } from "../api/contracts";
import { dressRig } from "./finish";
import { finishFor } from "./look";
import { buildRig, setPartGlow, setPartOpacity } from "./rig";

/** A part as the model has it: a box with positions and normals, no texture coordinates, one named material. */
function box(name: string, materialName: string, size: [number, number, number] = [0.1, 0.002, 0.07]): Mesh {
  const geometry = new BoxGeometry(...size);
  geometry.deleteAttribute("uv");
  const material = new MeshStandardMaterial({ color: 0x808080, metalness: 1, roughness: 0.35 });
  material.name = materialName;
  const mesh = new Mesh(geometry, material);
  mesh.name = name;
  return mesh;
}

function rigOf(...meshes: Mesh[]) {
  const scene = new Group();
  scene.add(...meshes);
  const manifest = {
    parts: meshes.map((mesh) => ({
      id: mesh.name,
      node_name: mesh.name,
      bbox_mm: { min: [0, 0, 0], max: [1, 1, 1] },
      explode_vector: [0, 0, 0],
    })),
    steps: [],
    cameras: {},
  } as unknown as ModelManifest;
  return buildRig(scene, manifest);
}

const materialOf = (rig: ReturnType<typeof rigOf>, id: string) => rig.parts.get(id)!.materials[0] as MeshStandardMaterial;

describe("dressing a rig", () => {
  it("gives a part its finish's colour, metalness, roughness and reflection", () => {
    const rig = rigOf(box("platter_1", "aluminium_mirror"));
    dressRig(rig);
    const finish = finishFor("aluminium_mirror", "platter_1")!;
    const material = materialOf(rig, "platter_1");
    expect(material.color.toArray().map((value) => +value.toFixed(4))).toEqual(finish.color);
    expect(material.metalness).toBe(finish.metalness);
    expect(material.roughness).toBe(finish.roughness);
    expect(material.envMapIntensity).toBe(finish.reflection);
    expect(material.roughnessMap).toBeNull();
    expect(material.map).toBeNull();
  });

  it("leaves a plain part's geometry as the file has it", () => {
    const platter = box("platter_1", "aluminium_mirror");
    const rig = rigOf(platter);
    dressRig(rig);
    expect(rig.parts.get("platter_1")!.meshes[0]!.geometry).toBe(platter.geometry);
  });

  it("gives a brushed part streaks, on its own copy of the geometry with texture coordinates", () => {
    const lid = box("lid", "aluminium_brushed");
    const rig = rigOf(lid);
    dressRig(rig);
    const mesh = rig.parts.get("lid")!.meshes[0]!;
    expect(materialOf(rig, "lid").roughnessMap).not.toBeNull();
    expect(mesh.geometry).not.toBe(lid.geometry);
    expect(mesh.geometry.getAttribute("uv").count).toBe(lid.geometry.getAttribute("position").count);
    expect(lid.geometry.getAttribute("uv")).toBeUndefined();
  });

  it("shares one streak texture between brushed parts, and gives the body another", () => {
    const rig = rigOf(box("lid", "aluminium_brushed"), box("head_arm", "aluminium_brushed"), box("base", "aluminium_brushed"));
    dressRig(rig);
    expect(materialOf(rig, "head_arm").roughnessMap).toBe(materialOf(rig, "lid").roughnessMap);
    expect(materialOf(rig, "base").roughnessMap).not.toBe(materialOf(rig, "lid").roughnessMap);
    expect(materialOf(rig, "base").color.r).toBeLessThan(materialOf(rig, "lid").color.r / 3);
  });

  it("fits the label's picture once across its face: the coordinates run from 0 to 1", () => {
    const rig = rigOf(box("lid_label", "plastic_white", [0.08, 0.0003, 0.06]));
    dressRig(rig);
    const material = materialOf(rig, "lid_label");
    expect(material.map).not.toBeNull();
    expect(material.color.toArray()).toEqual([1, 1, 1]);
    const uv = rig.parts.get("lid_label")!.meshes[0]!.geometry.getAttribute("uv");
    const values = [...(uv.array as Float32Array)];
    expect(Math.min(...values)).toBeCloseTo(0, 5);
    expect(Math.max(...values)).toBeCloseTo(1, 5);
  });

  it("leaves a material the worker did not write alone", () => {
    const tool = box("torx_screwdriver", "Material_0");
    const rig = rigOf(tool);
    dressRig(rig);
    const material = materialOf(rig, "torx_screwdriver");
    expect(material.roughness).toBe(0.35);
    expect(material.color.getHex()).toBe(0x808080);
    expect(rig.parts.get("torx_screwdriver")!.meshes[0]!.geometry).toBe(tool.geometry);
  });

  it("leaves a material that is not a standard one alone", () => {
    const flat = box("lid", "aluminium_brushed");
    flat.material = new MeshBasicMaterial({ color: 0x112233, name: "aluminium_brushed" });
    const rig = rigOf(flat);
    expect(() => dressRig(rig)).not.toThrow();
    expect((rig.parts.get("lid")!.materials[0] as MeshBasicMaterial).color.getHex()).toBe(0x112233);
  });

  it("frees what it made, and only that", () => {
    const lid = box("lid", "aluminium_brushed");
    const rig = rigOf(lid, box("pcb", "pcb_green"));
    const undress = dressRig(rig);
    const freed: string[] = [];
    materialOf(rig, "lid").roughnessMap!.addEventListener("dispose", () => freed.push("streaks"));
    materialOf(rig, "pcb").map!.addEventListener("dispose", () => freed.push("board"));
    rig.parts.get("lid")!.meshes[0]!.geometry.addEventListener("dispose", () => freed.push("copy"));
    lid.geometry.addEventListener("dispose", () => freed.push("the file's geometry"));
    undress();
    expect(freed.sort()).toEqual(["board", "copy", "streaks"]);
  });
});

describe("a ghost", () => {
  it("carries no picture, only the plain colour, and gets the picture back when solid again", () => {
    const rig = rigOf(box("lid_label", "plastic_white"));
    dressRig(rig);
    const part = rig.parts.get("lid_label")!;
    const material = materialOf(rig, "lid_label");
    const picture = material.map;
    setPartOpacity(part, 0.12);
    expect(material.map).toBeNull();
    expect(material.color.toArray().map((value) => +value.toFixed(4))).toEqual(finishFor("plastic_white", "lid_label")!.color);
    setPartOpacity(part, 1);
    expect(material.map).toBe(picture);
    expect(material.color.toArray()).toEqual([1, 1, 1]);
  });

  it("keeps its picture while it fades in or out", () => {
    const rig = rigOf(box("pcb", "pcb_green"));
    dressRig(rig);
    setPartOpacity(rig.parts.get("pcb")!, 0, true);
    expect(materialOf(rig, "pcb").map).not.toBeNull();
  });
});

describe("the mark on the part a step is about", () => {
  it("lets it mirror more of the studio, with a hint of the outline's colour, and takes both back", () => {
    const rig = rigOf(box("platter_1", "aluminium_mirror"));
    dressRig(rig);
    const part = rig.parts.get("platter_1")!;
    const material = materialOf(rig, "platter_1");
    const rest = material.envMapIntensity;
    setPartGlow(part, true);
    expect(material.envMapIntensity).toBeGreaterThan(rest);
    expect(material.emissive.r).toBeGreaterThan(material.emissive.b);
    // A hint: a strong tint is what made the platter a peach-coloured disc.
    expect(material.emissiveIntensity).toBeLessThanOrEqual(0.05);
    setPartGlow(part, true);
    expect(material.envMapIntensity).toBeCloseTo(rest * 1.2, 6);
    setPartGlow(part, false);
    expect(material.envMapIntensity).toBe(rest);
    expect(material.emissive.toArray()).toEqual([0, 0, 0]);
  });

  it("does not tint a picture", () => {
    const rig = rigOf(box("lid_label", "plastic_white"));
    dressRig(rig);
    setPartGlow(rig.parts.get("lid_label")!, true);
    expect(materialOf(rig, "lid_label").emissive.toArray()).toEqual([0, 0, 0]);
  });
});
