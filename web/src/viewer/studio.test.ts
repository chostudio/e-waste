import { type Mesh, type MeshBasicMaterial, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { buildStudio, roomShade, studioPanels } from "./studio";

describe("the studio's light panels", () => {
  const panels = studioPanels();
  const named = (name: string) => panels.find((panel) => panel.name === name)!;
  const flux = (panel: (typeof panels)[number]) => panel.power * panel.width * panel.height;

  it("gives each panel its own name, a size and some light", () => {
    expect(new Set(panels.map((panel) => panel.name)).size).toBe(panels.length);
    for (const panel of panels) {
      expect(panel.width, panel.name).toBeGreaterThan(0);
      expect(panel.height, panel.name).toBeGreaterThan(0);
      expect(panel.power, panel.name).toBeGreaterThan(0);
      expect(panel.core, panel.name).toBeGreaterThanOrEqual(0);
      expect(panel.core, panel.name).toBeLessThan(1);
    }
  });

  it("hangs the key over the bench, and makes it the panel that sends the most light", () => {
    const key = named("key");
    expect(key.position[1]).toBeGreaterThan(0);
    for (const panel of panels) if (panel !== key) expect(flux(panel), panel.name).toBeLessThan(flux(key));
  });

  it("divides the key into panes, as a window is: the bars between them are what a mirror has to show", () => {
    expect(named("key").panes).toBeGreaterThanOrEqual(2);
    for (const panel of panels) {
      expect(Number.isInteger(panel.panes), panel.name).toBe(true);
      expect(panel.panes, panel.name).toBeGreaterThanOrEqual(1);
    }
  });

  it("lights the underside too, far weaker than the key: a board seen from below is not black", () => {
    const below = panels.filter((panel) => panel.position[1] < 0);
    expect(below.length).toBeGreaterThan(0);
    for (const panel of below) expect(flux(panel)).toBeLessThan(flux(named("key")) / 2);
  });

  it("leaves dark between the panels above, so a mirror shows more than one even white", () => {
    // The share of the sky a panel covers, seen from the bench: its area over its distance squared.
    const share = panels
      .filter((panel) => panel.position[1] > 0)
      .reduce((sum, panel) => sum + (panel.width * panel.height) / panel.position.reduce((d, v) => d + v * v, 0), 0);
    expect(share).toBeLessThan(Math.PI); // half of the upper half of the sphere
  });

  it("keeps every panel inside the room", () => {
    for (const panel of panels) {
      expect(Math.hypot(...panel.position), panel.name).toBeLessThan(10);
      expect(Math.hypot(...panel.position), panel.name).toBeGreaterThan(1);
    }
  });

  it("hands out fresh panels each time", () => {
    studioPanels()[0]!.position[1] = -99;
    expect(studioPanels()[0]!.position[1]).not.toBe(-99);
  });
});

describe("the studio as a scene", () => {
  it("is the room and one face for each panel, each where its panel hangs and turned to the bench", () => {
    const studio = buildStudio();
    const panels = studioPanels();
    expect(studio.scene.children).toHaveLength(panels.length + 1);
    for (const panel of panels) {
      const mesh = studio.scene.getObjectByName(panel.name) as Mesh;
      expect(mesh.position.toArray(), panel.name).toEqual(panel.position);
      // Its own z axis points at the origin.
      const facing = new Vector3(0, 0, 1).applyQuaternion(mesh.quaternion);
      expect(facing.dot(mesh.position.clone().normalize().negate()), panel.name).toBeCloseTo(1, 5);
      // Its light is its power: a colour past 1, which the bake keeps.
      expect((mesh.material as MeshBasicMaterial).color.r, panel.name).toBeCloseTo(panel.power, 6);
    }
    studio.dispose();
  });

  it("frees every texture, geometry and material it made", () => {
    const studio = buildStudio();
    let made = 0;
    let freed = 0;
    studio.scene.traverse((object) => {
      const mesh = object as Mesh;
      if (!mesh.isMesh) return;
      const material = mesh.material as MeshBasicMaterial;
      for (const each of [mesh.geometry, material, material.map]) {
        if (!each) continue;
        made++;
        each.addEventListener("dispose", () => freed++);
      }
    });
    studio.dispose();
    expect(made).toBe(studioPanels().length * 3 + 2);
    expect(freed).toBe(made);
  });
});

describe("the room's walls", () => {
  it("are darkest at the floor and lightest at the ceiling", () => {
    let last = -1;
    for (let height = -1; height <= 1; height += 0.125) {
      expect(roomShade(height)).toBeGreaterThanOrEqual(last);
      last = roomShade(height);
    }
    expect(roomShade(1)).toBeGreaterThan(roomShade(-1));
  });

  it("are dim, and never black", () => {
    expect(roomShade(-1)).toBeGreaterThan(0);
    expect(roomShade(1)).toBeLessThan(0.5);
  });

  it("stay in range past the floor and the ceiling", () => {
    expect(roomShade(-5)).toBe(roomShade(-1));
    expect(roomShade(5)).toBe(roomShade(1));
  });
});
