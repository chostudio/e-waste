import { describe, expect, it } from "vitest";
import { readJson } from "../test/fixtures";
import type { PartsList } from "./contracts";
import { findSource, parsePointer, safeUrl, sourceLabel } from "./sources";

const sources = readJson<PartsList>("schemas/examples/hdd_demo/parts_list.json").sources;

describe("sources", () => {
  it("splits a pointer into the source id and the place in it", () => {
    expect(parsePointer("S2#step1-2")).toEqual({ id: "S2", detail: "step1-2" });
    expect(parsePointer("T1")).toEqual({ id: "T1", detail: null });
  });

  it("finds a step's source and names it from its URL when it has no title", () => {
    const source = findSource("S1#step2", sources);
    expect(source?.kind).toBe("ifixit_guide");
    expect(sourceLabel(source!)).toBe("WD Blue Hard Drive Teardown");
    expect(sourceLabel(findSource("T1", sources)!)).toBe("templates/categories/hdd_35.json");
    expect(findSource("S9", sources)).toBeNull();
  });

  it("links only http and https URLs", () => {
    expect(safeUrl("https://www.ifixit.com/Guide/x/1")).toBe("https://www.ifixit.com/Guide/x/1");
    expect(safeUrl("javascript:alert(1)")).toBeNull();
    expect(safeUrl("not a url")).toBeNull();
    expect(safeUrl(undefined)).toBeNull();
  });
});
