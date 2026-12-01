import { describe, expect, it } from "vitest";
import { DELETE_DEMO_JOB, DELETE_OWN_JOB, deleteOffer, uploadDeleteOffer } from "./deletion";
import { failureNote } from "./failure";
import type { Screen } from "./polling";
import type { StatusDocument } from "./status";

// Once started, the job is the job screens' to delete.
const started = { step: "started", job: { id: "j", status: "extracting_frames" } as StatusDocument } as const;

const SCREENS: Screen[] = ["progress", "confirm", "ideas", "manual", "blocked", "failed"];

describe("deletion", () => {
  it("offers 'Delete this job and its video' on every screen of the user's own job", () => {
    for (const screen of SCREENS) expect(deleteOffer(screen, false), screen).toBe(DELETE_OWN_JOB);
    expect(DELETE_OWN_JOB).toBe("Delete this job and its video");
  });

  it("offers deletion of the demo job only on the failed screen", () => {
    expect(SCREENS.filter((screen) => deleteOffer(screen, true) !== null)).toEqual(["failed"]);
    expect(deleteOffer("failed", true)).toBe(DELETE_DEMO_JOB);
  });

  it("offers deletion while uploading once a job exists, and not before", () => {
    expect(uploadDeleteOffer({ step: "creating" })).toBeNull();
    expect(uploadDeleteOffer({ step: "uploading", jobId: "j", loaded: 0, total: 1 })).toBe(DELETE_OWN_JOB);
    expect(uploadDeleteOffer({ step: "starting", jobId: "j" })).toBe(DELETE_OWN_JOB);
    expect(uploadDeleteOffer({ step: "stopped", jobId: "j", message: "m", retry: "upload" })).toBe(DELETE_OWN_JOB);
    expect(uploadDeleteOffer({ step: "stopped", jobId: null, message: "m", retry: null })).toBeNull();
    expect(uploadDeleteOffer(started)).toBeNull();
    expect(uploadDeleteOffer({ step: "cancelled", jobId: "j" })).toBeNull();
  });
});

describe("failure note", () => {
  it("adds one plain sentence when the replay found no fixture, and nothing otherwise", () => {
    expect(failureNote("no fixture for stage detector, key 4f2a (fixtures/detector/4f2a.json).")).toBe(
      "Live model access is not set up yet, so the app cannot identify a device from your own video.",
    );
    expect(failureNote("The video is 31.0 seconds long; the limit is 30 seconds. Record a shorter clip.")).toBeNull();
    expect(failureNote(undefined)).toBeNull();
  });
});
