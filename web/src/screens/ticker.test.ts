import { describe, expect, it } from "vitest";
import type { StageStatus } from "../api/status";
import { tickerStages, toPlay } from "./ticker";

const stages: StageStatus[] = [
  { name: "media", status: "done" },
  { name: "detector", status: "done" },
  { name: "researcher", status: "done" },
  { name: "teardown", status: "pending" },
];

describe("the stages the ticker plays", () => {
  it("plays every done stage it has not shown, in pipeline order", () => {
    expect(toPlay(stages, new Set())).toEqual(["media", "detector", "researcher"]);
    expect(toPlay(stages, new Set(["media", "detector"]))).toEqual(["researcher"]);
  });

  it("plays nothing once every done stage was shown, and never a stage that is not done", () => {
    expect(toPlay(stages, new Set(["media", "detector", "researcher"]))).toEqual([]);
    expect(toPlay([{ name: "media", status: "running" }], new Set())).toEqual([]);
  });
});

describe("the stage list while the ticker plays", () => {
  const queue = ["media", "detector", "researcher"];
  const statuses = (step: number) => tickerStages(stages, queue, step).map((stage) => stage.status);

  it("runs the first stage of the queue at the start, with the rest waiting", () => {
    expect(statuses(0)).toEqual(["running", "pending", "pending", "pending"]);
  });

  it("marks the played stages done and runs the next one", () => {
    expect(statuses(2)).toEqual(["done", "done", "running", "pending"]);
  });

  it("shows the server's own statuses once the whole queue has played", () => {
    expect(statuses(3)).toEqual(stages.map((stage) => stage.status));
  });
});
