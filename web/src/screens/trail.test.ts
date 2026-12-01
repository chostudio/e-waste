import { describe, expect, it } from "vitest";
import { TRAIL, trailStep } from "./trail";

describe("the trail at the top of a job screen", () => {
  it("has three steps: confirm, choose, build", () => {
    expect(TRAIL).toEqual(["Confirm", "Choose", "Build"]);
  });

  it("is on Confirm until the product is confirmed", () => {
    expect(trailStep("uploaded")).toBe(0);
    expect(trailStep("detecting")).toBe(0);
    expect(trailStep("awaiting_product_confirm")).toBe(0);
  });

  it("is on Choose from the teardown until a build is chosen", () => {
    expect(trailStep("tearing_down")).toBe(1);
    expect(trailStep("safety_review")).toBe(1);
    expect(trailStep("awaiting_build_choice")).toBe(1);
  });

  it("is on Build while the manual is made and when it is ready", () => {
    expect(trailStep("writing_manual")).toBe(2);
    expect(trailStep("modeling")).toBe(2);
    expect(trailStep("ready")).toBe(2);
  });

  it("shows no step for a job that stopped, or for a status it does not know", () => {
    expect(trailStep("blocked")).toBeNull();
    expect(trailStep("failed")).toBeNull();
    expect(trailStep("something_new")).toBeNull();
  });
});
