import { describe, expect, it } from "vitest";
import { MAX_BACKOFF_INTERVALS, nextPollDelay, POLL_INTERVAL_MS, screenFor, shouldPoll } from "./polling";
import type { JobStatus } from "./status";

const RUNNING: JobStatus[] = [
  "uploaded",
  "extracting_frames",
  "detecting",
  "researching",
  "tearing_down",
  "safety_review",
  "ideating",
  "writing_manual",
  "modeling",
];
const STOPPED: JobStatus[] = ["awaiting_product_confirm", "awaiting_build_choice", "ready", "blocked", "failed"];

describe("polling", () => {
  it("polls every 2 seconds while the job runs", () => {
    for (const status of RUNNING) {
      expect(shouldPoll(status), status).toBe(true);
      expect(nextPollDelay(status), status).toBe(2000);
    }
  });

  it("stops at a pause, at ready, at blocked and at failed", () => {
    for (const status of STOPPED) {
      expect(shouldPoll(status), status).toBe(false);
      expect(nextPollDelay(status), status).toBeNull();
    }
  });

  it("starts again once a post moves the job on", () => {
    // The answer to POST /confirm is the job in tearing_down: polling resumes from that answer.
    expect(nextPollDelay("awaiting_product_confirm")).toBeNull();
    expect(nextPollDelay("tearing_down")).toBe(POLL_INTERVAL_MS);
  });

  it("slows down after failed requests, up to a cap", () => {
    expect(nextPollDelay("detecting", 1)).toBe(2 * POLL_INTERVAL_MS);
    expect(nextPollDelay("detecting", 50)).toBe(MAX_BACKOFF_INTERVALS * POLL_INTERVAL_MS);
    expect(nextPollDelay("ready", 3)).toBeNull();
  });
});

describe("screens", () => {
  it("shows each status on its screen", () => {
    for (const status of RUNNING) expect(screenFor(status)).toBe("progress");
    expect(screenFor("awaiting_product_confirm")).toBe("confirm");
    expect(screenFor("awaiting_build_choice")).toBe("ideas");
    expect(screenFor("ready")).toBe("manual");
    expect(screenFor("blocked")).toBe("blocked");
    expect(screenFor("failed")).toBe("failed");
  });
});
