import { describe, expect, it } from "vitest";
import { recordedInputs, statusDoc } from "../test/fixtures";
import { jsonEqual, nextRecordedInput } from "./recorded";

const [inventory, confirm, choose] = recordedInputs();

describe("the demo's recorded inputs", () => {
  it("are /inventory, /confirm, /choose, in that order", () => {
    expect(recordedInputs().map((entry) => entry.endpoint)).toEqual(["/inventory", "/confirm", "/choose"]);
  });

  it("at the product pause, offer the inventory first", () => {
    const job = statusDoc("awaiting_product_confirm", ["detection_result", "verified_product"]);
    expect(nextRecordedInput(job)).toEqual(inventory);
  });

  it("offer the confirmation once the inventory is stored", () => {
    const job = statusDoc("awaiting_product_confirm", ["detection_result", "verified_product", "user_inventory"]);
    expect(nextRecordedInput(job)).toEqual(confirm);
  });

  it("treat a stored inventory with its keys in another order as sent", () => {
    const job = statusDoc("awaiting_product_confirm", ["detection_result"]);
    const reordered = Object.fromEntries(Object.entries(inventory!.body).reverse());
    job.artifacts.user_inventory = { version: 1, payload: reordered as never };
    expect(nextRecordedInput(job)).toEqual(confirm);
  });

  it("offer the inventory again when the stored one differs", () => {
    const job = statusDoc("awaiting_product_confirm", ["detection_result"]);
    job.artifacts.user_inventory = { version: 1, payload: { extras: [], tools: [], constraints: [] } };
    expect(nextRecordedInput(job)).toEqual(inventory);
  });

  it("at the build pause, offer the choice", () => {
    const job = statusDoc("awaiting_build_choice", ["parts_list", "safety_report", "user_inventory", "build_ideas"]);
    expect(nextRecordedInput(job)).toEqual(choose);
  });

  it("offer nothing once the choice is made, while the job runs, or at the end", () => {
    expect(nextRecordedInput(statusDoc("awaiting_build_choice", ["user_inventory", "chosen_build"]))).toBeNull();
    expect(nextRecordedInput(statusDoc("detecting", []))).toBeNull();
    expect(nextRecordedInput(statusDoc("ready", ["user_inventory", "chosen_build"]))).toBeNull();
  });

  it("offer nothing on a job that is not the demo", () => {
    const job = statusDoc("awaiting_product_confirm", []);
    delete job.recorded_inputs;
    expect(nextRecordedInput(job)).toBeNull();
  });
});

describe("jsonEqual", () => {
  it("compares JSON values by structure", () => {
    expect(jsonEqual({ a: [1, { b: 2 }] }, { a: [1, { b: 2 }] })).toBe(true);
    expect(jsonEqual({ a: 1, b: 2 }, { b: 2, a: 1 })).toBe(true);
    expect(jsonEqual([1, 2], [2, 1])).toBe(false);
    expect(jsonEqual({ a: 1 }, { a: 1, b: undefined })).toBe(false);
    expect(jsonEqual({}, [])).toBe(false);
    expect(jsonEqual(null, {})).toBe(false);
  });
});
