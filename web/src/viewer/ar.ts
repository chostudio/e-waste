// "View in AR" without <model-viewer> (web-client requirement 10): AR shows the static exploded model.
// iOS: a plain <a rel="ar"> to the USDZ, which AR Quick Look opens; Apple requires one <img> child.
// Android: a Scene Viewer intent that opens the exploded GLB. The intent needs an absolute file URL.
import type { ModelManifest } from "../api/contracts";

export type Platform = "ios" | "android" | "other";

export type ArLink =
  | { kind: "ios"; href: string; thumbnail: string | null }
  | { kind: "android"; href: string };

export function detectPlatform(userAgent: string, maxTouchPoints: number, supportsArRel: boolean): Platform {
  if (/android/i.test(userAgent)) return "android";
  // iPadOS reports a Mac user agent; touch points tell them apart.
  if (supportsArRel || /iPhone|iPad|iPod/.test(userAgent) || (/Macintosh/.test(userAgent) && maxTouchPoints > 1)) {
    return "ios";
  }
  return "other";
}

/** The browser this page runs in. */
export function currentPlatform(): Platform {
  let supportsArRel = false;
  try {
    supportsArRel = document.createElement("a").relList.supports("ar");
  } catch {
    supportsArRel = false;
  }
  return detectPlatform(navigator.userAgent, navigator.maxTouchPoints ?? 0, supportsArRel);
}

/**
 * The AR link for `platform`, or null when it has none: no link outside iOS and Android, and none when the
 * manifest's key for that platform is null or the status document's `files` map has no URL for it.
 */
export function arLink(
  platform: Platform,
  manifest: ModelManifest,
  files: Record<string, string>,
  pageUrl: string,
  title: string,
): ArLink | null {
  const urlFor = (key: string | null | undefined) => (key && files[key] ? new URL(files[key], pageUrl).href : null);
  if (platform === "ios") {
    const href = urlFor(manifest.usdz_key);
    return href ? { kind: "ios", href, thumbnail: urlFor(manifest.thumbnail_key) } : null;
  }
  if (platform === "android") {
    const file = urlFor(manifest.exploded_glb_key);
    if (!file) return null;
    const query = `file=${encodeURIComponent(file)}&mode=ar_preferred&title=${encodeURIComponent(title)}`;
    const fallback = encodeURIComponent(pageUrl);
    const href =
      `intent://arvr.google.com/scene-viewer/1.0?${query}#Intent;scheme=https;` +
      `package=com.google.android.googlequicksearchbox;action=android.intent.action.VIEW;` +
      `S.browser_fallback_url=${fallback};end;`;
    return { kind: "android", href };
  }
  return null;
}
