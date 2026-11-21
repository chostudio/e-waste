// What the client checks before it sends a clip (web-client requirement 2): the length, read in the browser,
// and the size, against the max_bytes that POST /api/jobs answers with. The server checks both again: /uploaded
// the size, the media stage the length.

export const MAX_SECONDS = 30;

const MB = 1_000_000;

/**
 * The upload size limit the backend publishes (backend/README.md): its default max_bytes. A file over it is
 * refused before POST /api/jobs, so it never spends the rate limit. The ticket's own max_bytes is still checked
 * after the job exists, in case the server runs with another limit.
 */
export const PUBLISHED_MAX_BYTES = 300_000_000;

/**
 * Why a picked file cannot be sent, or null when it may be. `seconds` is null when this browser could not read
 * the clip's length; the clip then goes ahead and the media stage checks it.
 */
export function clipRefusal(type: string, seconds: number | null): string | null {
  // An empty type is allowed: some phones save clips the browser cannot name.
  if (type && !type.startsWith("video/")) return "This file is not a video. Record or choose a video clip.";
  if (seconds === null || !Number.isFinite(seconds)) return null;
  if (seconds > MAX_SECONDS) {
    // Rounded up, so a clip just over the limit never reads as exactly 30.0 seconds.
    const shown = (Math.ceil(seconds * 10) / 10).toFixed(1);
    return `The clip is ${shown} seconds long; the limit is ${MAX_SECONDS} seconds. Record a shorter clip.`;
  }
  return null;
}

/** Why a file of this size cannot be sent, or null when it may be. */
export function sizeRefusal(bytes: number, maxBytes: number): string | null {
  if (bytes === 0) return "The file is empty. Record the clip again.";
  if (bytes > maxBytes) {
    const size = Math.ceil(bytes / MB);
    const limit = Math.floor(maxBytes / MB);
    return `The video is ${size} MB; the limit is ${limit} MB. Record a shorter clip.`;
  }
  return null;
}

/** "45% (12.3 of 27.1 MB)" */
export function progressText(loaded: number, total: number): string {
  const percent = total > 0 ? Math.min(100, Math.floor((loaded / total) * 100)) : 0;
  return `${percent}% (${(loaded / MB).toFixed(1)} of ${(total / MB).toFixed(1)} MB)`;
}
