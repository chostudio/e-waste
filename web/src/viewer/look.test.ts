import { describe, expect, it } from "vitest";
import { finishFor, luminance } from "./look";

/** Every material name the model worker writes (blender/worker.py, MATERIALS), on a part that carries it. */
const WORKER_MATERIALS: [string, string][] = [
  ["aluminium_brushed", "lid"],
  ["aluminium_brushed", "base"],
  ["aluminium_mirror", "platter_1"],
  ["steel", "lid_screw_1"],
  ["pcb_green", "pcb"],
  ["plastic_black", "head_dock"],
  ["plastic_white", "lid_label"],
  ["magnet_grey", "vcm_top_plate"],
  ["brass", "inv_nut"],
  ["rubber", "gasket"],
];

describe("luminance", () => {
  it("is 0 for black, 1 for white, and weighs green most", () => {
    expect(luminance([0, 0, 0])).toBe(0);
    expect(luminance([1, 1, 1])).toBeCloseTo(1, 6);
    expect(luminance([0, 1, 0])).toBeGreaterThan(luminance([1, 0, 0]));
    expect(luminance([1, 0, 0])).toBeGreaterThan(luminance([0, 0, 1]));
  });
});

describe("the finish of a part", () => {
  it("knows every material the worker writes", () => {
    for (const [material, part] of WORKER_MATERIALS) expect(finishFor(material, part), material).not.toBeNull();
  });

  it("leaves a material it does not know alone, such as a tool's own textured one", () => {
    expect(finishFor("Material_0", "torx_screwdriver")).toBeNull();
    expect(finishFor("", "lid")).toBeNull();
    expect(finishFor("constructor", "lid")).toBeNull();
  });

  it("makes the platter a mirror: full metal, smoother than everything else", () => {
    const platter = finishFor("aluminium_mirror", "platter_1")!;
    expect(platter.metalness).toBe(1);
    expect(platter.roughness).toBeLessThanOrEqual(0.06);
    for (const [material, part] of WORKER_MATERIALS) {
      if (material === "aluminium_mirror") continue;
      expect(finishFor(material, part)!.roughness, material).toBeGreaterThan(platter.roughness * 2);
    }
  });

  it("brushes the lid", () => {
    expect(finishFor("aluminium_brushed", "lid")!.surface).toBe("brushed");
  });

  it("makes the body much darker than the lid, though both carry the same material", () => {
    const lid = finishFor("aluminium_brushed", "lid")!;
    for (const id of ["base", "base_wall_front", "base_wall_left"]) {
      const body = finishFor("aluminium_brushed", id)!;
      expect(luminance(body.color), id).toBeLessThan(luminance(lid.color) / 3);
      expect(body.surface, id).toBe("cast");
    }
  });

  it("takes only the base for the body", () => {
    const lid = finishFor("aluminium_brushed", "lid")!;
    for (const id of ["head_arm", "baseball", "lid_base", "database"]) {
      expect(finishFor("aluminium_brushed", id), id).toEqual(lid);
    }
  });

  it("draws a label only on a label, and a board on every board", () => {
    expect(finishFor("plastic_white", "lid_label")!.surface).toBe("label");
    expect(finishFor("plastic_white", "head_ramp")!.surface).toBe("plain");
    expect(finishFor("pcb_green", "pcb")!.surface).toBe("board");
  });

  it("has no black part, and no white one among those that scatter light: the key must not blow them out", () => {
    for (const [material, part] of WORKER_MATERIALS) {
      const finish = finishFor(material, part)!;
      expect(luminance(finish.color), material).toBeGreaterThanOrEqual(0.012);
      // A metal's colour is how much of the studio it mirrors, and a mirror mirrors nearly all of it.
      expect(luminance(finish.color), material).toBeLessThanOrEqual(finish.metalness === 1 ? 0.97 : 0.75);
      for (const channel of finish.color) {
        expect(channel).toBeGreaterThanOrEqual(0);
        expect(channel).toBeLessThanOrEqual(1);
      }
    }
  });

  it("keeps roughness, metalness and reflection strength in range", () => {
    for (const [material, part] of WORKER_MATERIALS) {
      const finish = finishFor(material, part)!;
      expect(finish.roughness, material).toBeGreaterThan(0);
      expect(finish.roughness, material).toBeLessThanOrEqual(1);
      expect(finish.metalness, material).toBeGreaterThanOrEqual(0);
      expect(finish.metalness, material).toBeLessThanOrEqual(1);
      expect(finish.reflection, material).toBeGreaterThan(0);
      expect(finish.reflection, material).toBeLessThanOrEqual(2);
    }
  });

  it("tells the magnet plates from the aluminium: warmer and shinier", () => {
    const plate = finishFor("magnet_grey", "vcm_top_plate")!;
    const lid = finishFor("aluminium_brushed", "lid")!;
    expect(plate.metalness).toBe(1);
    expect(plate.roughness).toBeLessThan(lid.roughness);
    expect(plate.color[0] - plate.color[2]).toBeGreaterThan(lid.color[0] - lid.color[2]);
  });

  it("gives back a fresh object each time, so a caller may change it", () => {
    const first = finishFor("steel", "a")!;
    first.color[0] = 0;
    expect(finishFor("steel", "a")!.color[0]).toBeGreaterThan(0);
  });
});
