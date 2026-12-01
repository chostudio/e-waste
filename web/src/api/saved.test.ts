import { describe, expect, it } from "vitest";
import { ApiError } from "./client";
import {
  backLabel,
  BACK_TO_START,
  canStartNew,
  decodeStored,
  DELETE_AND_GO_BACK,
  encodeStored,
  leaveAction,
  reopenLabel,
  restoreOutcome,
} from "./saved";

describe("leaving a job", () => {
  it("deletes the user's own job before going back, and only forgets the demo job", () => {
    expect(leaveAction(false, false)).toBe("delete");
    expect(leaveAction(true, false)).toBe("forget");
  });

  it("keeps the user's own job for Exit on the manual, and still forgets the demo", () => {
    expect(leaveAction(false, true)).toBe("keep");
    expect(leaveAction(true, true)).toBe("forget");
  });

  it("says in the button that an own job is deleted", () => {
    expect(backLabel(false)).toBe(DELETE_AND_GO_BACK);
    expect(backLabel(true)).toBe(BACK_TO_START);
  });
});

describe("a stored job that is not open", () => {
  it("is gone only on a 404; a network error or a server error leaves it to try again", () => {
    expect(restoreOutcome(new ApiError("Not found.", 404))).toBe("gone");
    expect(restoreOutcome(new TypeError("Failed to fetch"))).toBe("unreachable");
    expect(restoreOutcome(new ApiError("Down.", 503))).toBe("unreachable");
  });

  it("offers Try again after a failed reopen", () => {
    expect(reopenLabel(false)).toBe("Reopen your last job");
    expect(reopenLabel(true)).toBe("Try again");
  });

  it("blocks starting a new job until it is reopened or deleted", () => {
    expect(canStartNew(null)).toBe(true);
    expect(canStartNew({ id: "j", failed: false })).toBe(false);
    expect(canStartNew({ id: "j", failed: true })).toBe(false);
  });
});

describe("the job id stored in this tab", () => {
  it("keeps the demo mark together with the id", () => {
    expect(decodeStored(encodeStored({ id: "j1", demo: true }))).toEqual({ id: "j1", demo: true });
    expect(decodeStored(encodeStored({ id: "j2", demo: false }))).toEqual({ id: "j2", demo: false });
  });

  it("reads a bare id, as an earlier version stored it, as the user's own job", () => {
    expect(decodeStored("abc")).toEqual({ id: "abc", demo: false });
  });

  it("reads nothing, or something unusable, as no job", () => {
    expect(decodeStored(null)).toBeNull();
    expect(decodeStored("")).toBeNull();
    expect(decodeStored('{"id":5}')).toBeNull();
  });

  it("drops a demo job that cannot be reached, whatever the reason, and never offers it as saved", () => {
    expect(restoreOutcome(new TypeError("Failed to fetch"), true)).toBe("drop");
    expect(restoreOutcome(new ApiError("Down.", 503), true)).toBe("drop");
    expect(restoreOutcome(new ApiError("Not found.", 404), true)).toBe("drop");
  });
});
