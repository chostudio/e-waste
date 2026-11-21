import { describe, expect, it } from "vitest";
import { demoManifest } from "../test/fixtures";
import { arLink, arNeedsHttps, detectPlatform } from "./ar";

const manifest = demoManifest();
// The status document's `files` map, as the API builds it for the demo job.
const files = Object.fromEntries(
  [manifest.glb_key, manifest.exploded_glb_key, manifest.usdz_key, manifest.thumbnail_key].map((key) => [
    key!,
    `/api/demo/model/${key}`,
  ]),
);
const page = "https://example.test/";

describe("platform", () => {
  it("tells iOS, iPadOS, Android and the rest apart", () => {
    expect(detectPlatform("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)", 5, true)).toBe("ios");
    expect(detectPlatform("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)", 5, true)).toBe("ios");
    expect(detectPlatform("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)", 0, false)).toBe("other");
    expect(detectPlatform("Mozilla/5.0 (Linux; Android 15; Pixel 8)", 5, false)).toBe("android");
    expect(detectPlatform("Mozilla/5.0 (X11; Linux x86_64)", 0, false)).toBe("other");
  });

  it("calls an iPhone iOS only when rel=ar is supported, and rel=ar support alone is not iOS", () => {
    expect(detectPlatform("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)", 5, false)).toBe("other");
    expect(detectPlatform("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)", 5, false)).toBe("other");
    expect(detectPlatform("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)", 0, true)).toBe("other");
    expect(detectPlatform("Mozilla/5.0 (X11; Linux x86_64)", 0, true)).toBe("other");
  });
});

describe("View in AR", () => {
  it("links iOS to the USDZ with the thumbnail", () => {
    expect(arLink("ios", manifest, files, page, "Exploded model")).toEqual({
      kind: "ios",
      href: "https://example.test/api/demo/model/model_exploded.usdz",
      thumbnail: "https://example.test/api/demo/model/thumbnail.png",
    });
  });

  it("sends Android to Scene Viewer with the exploded GLB's absolute URL", () => {
    const link = arLink("android", manifest, files, page, "Exploded model");
    expect(link?.kind).toBe("android");
    expect(link?.href).toContain("intent://arvr.google.com/scene-viewer/1.0?file=");
    expect(link?.href).toContain(encodeURIComponent("https://example.test/api/demo/model/model_exploded.glb"));
    expect(link?.href).toContain("mode=ar_preferred");
    expect(link?.href).toMatch(/;end;$/);
  });

  it("gives Android no link for an http page, and says that https is the reason", () => {
    const http = "http://192.168.1.20:5173/";
    expect(arLink("android", manifest, files, http, "x")).toBeNull();
    expect(arNeedsHttps("android", manifest, files, http)).toBe(true);
    expect(arNeedsHttps("android", manifest, files, page)).toBe(false);
    expect(arNeedsHttps("android", { ...manifest, exploded_glb_key: null }, files, http)).toBe(false);
    expect(arNeedsHttps("ios", manifest, files, http)).toBe(false);
  });

  it("refuses a file URL that is not https even when the page is", () => {
    const odd = { [manifest.exploded_glb_key!]: "http://cdn.example.test/model_exploded.glb" };
    expect(arLink("android", manifest, odd, page, "x")).toBeNull();
  });

  it("is hidden when the key is null, the file has no URL, or the platform has no AR", () => {
    expect(arLink("ios", { ...manifest, usdz_key: null }, files, page, "x")).toBeNull();
    expect(arLink("android", { ...manifest, exploded_glb_key: null }, files, page, "x")).toBeNull();
    expect(arLink("android", manifest, {}, page, "x")).toBeNull();
    expect(arLink("other", manifest, files, page, "x")).toBeNull();
  });
});
