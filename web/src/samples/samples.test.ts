import { describe, expect, it } from "vitest";
import { DEPTH_TEXT, fallbackPoster, parseSamples } from "./samples";

describe("parseSamples", () => {
  it("is null when there is no list, so the start screen keeps its one demo button", () => {
    expect(parseSamples(undefined)).toBeNull();
    expect(parseSamples({ detail: "Not found." })).toBeNull();
    expect(parseSamples([])).toBeNull();
  });

  it("is null for a single sample, so one card does not replace the demo button", () => {
    expect(parseSamples([{ id: "hdd35", title: "Hard drive into a wall clock", device: "WD5000AAKX hard drive", depth: "manual" }])).toBeNull();
    expect(parseSamples([{ id: "hdd35", device: "WD5000AAKX hard drive" }, { id: "", device: "no id" }])).toBeNull();
  });

  it("keeps well-formed samples, fills a missing cover from ours, and reads only manual as manual", () => {
    const samples = parseSamples([
      { id: "hdd_demo", title: "Hard drive to wall clock", device: "Western Digital WD5000AAKX", depth: "manual" },
      { id: "router", device: "TP-Link TL-WR840N", poster_url: "/x/router.jpg", depth: "weird" },
      { id: "", device: "no id" },
      { id: "ghost", device: "A device we have no cover for" },
      "not an object",
    ]);
    expect(samples).toEqual([
      {
        id: "hdd_demo",
        title: "Hard drive to wall clock",
        device: "Western Digital WD5000AAKX",
        poster_url: "/samples/hdd35.jpg",
        clip_url: undefined,
        depth: "manual",
      },
      {
        id: "router",
        title: "TP-Link TL-WR840N",
        device: "TP-Link TL-WR840N",
        poster_url: "/x/router.jpg",
        clip_url: undefined,
        depth: "ideas",
      },
    ]);
  });
});

describe("fallbackPoster", () => {
  it("tells the 2.5-inch drive from the 3.5-inch one", () => {
    expect(fallbackPoster("hdd25", "Seagate ST250LM004")).toBe("/samples/hdd25.jpg");
    expect(fallbackPoster("hdd_demo", "Western Digital WD5000AAKX")).toBe("/samples/hdd35.jpg");
    expect(fallbackPoster("x", "LG GP60NS50 DVD writer")).toBe("/samples/dvd.jpg");
  });
});

describe("DEPTH_TEXT", () => {
  it("says plainly that the 3D manual covers hard drives for now", () => {
    expect(DEPTH_TEXT.ideas).toMatch(/3D manual covers hard drives for now/);
  });
});
