import { describe, expect, it } from "vitest";
import { clipRefusal, MAX_SECONDS, progressText, sizeRefusal } from "./limits";

describe("clip length", () => {
  it("accepts a clip of up to 30 seconds", () => {
    expect(MAX_SECONDS).toBe(30);
    expect(clipRefusal("video/mp4", 12)).toBeNull();
    expect(clipRefusal("video/quicktime", 30)).toBeNull();
  });

  it("refuses a clip over 30 seconds, and never shows it as exactly 30.0", () => {
    expect(clipRefusal("video/mp4", 30.04)).toBe(
      "The clip is 30.1 seconds long; the limit is 30 seconds. Record a shorter clip.",
    );
    expect(clipRefusal("video/mp4", 45)).toContain("45.0 seconds long");
  });

  it("lets a clip through when the browser cannot read its length: the media stage checks it", () => {
    expect(clipRefusal("video/webm", null)).toBeNull();
    expect(clipRefusal("video/webm", Number.POSITIVE_INFINITY)).toBeNull();
    expect(clipRefusal("video/webm", Number.NaN)).toBeNull();
  });

  it("refuses a file that is not a video, but not one with no type", () => {
    expect(clipRefusal("image/jpeg", null)).toBe("This file is not a video. Record or choose a video clip.");
    expect(clipRefusal("", 10)).toBeNull();
  });
});

describe("file size", () => {
  const max = 300_000_000;

  it("accepts a file up to max_bytes", () => {
    expect(sizeRefusal(1, max)).toBeNull();
    expect(sizeRefusal(max, max)).toBeNull();
  });

  it("refuses a file over max_bytes, and never shows the two sizes as equal", () => {
    expect(sizeRefusal(max + 1, max)).toBe("The video is 301 MB; the limit is 300 MB. Record a shorter clip.");
    expect(sizeRefusal(412_300_000, max)).toBe("The video is 413 MB; the limit is 300 MB. Record a shorter clip.");
  });

  it("refuses an empty file", () => {
    expect(sizeRefusal(0, max)).toBe("The file is empty. Record the clip again.");
  });
});

describe("upload progress", () => {
  it("shows the percentage and the megabytes sent", () => {
    expect(progressText(0, 27_100_000)).toBe("0% (0.0 of 27.1 MB)");
    expect(progressText(12_300_000, 27_100_000)).toBe("45% (12.3 of 27.1 MB)");
    expect(progressText(27_100_000, 27_100_000)).toBe("100% (27.1 of 27.1 MB)");
    expect(progressText(0, 0)).toBe("0% (0.0 of 0.0 MB)");
  });
});
