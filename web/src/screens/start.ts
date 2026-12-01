// What the start screen offers besides the demo drive. No React, so it is tested on its own.
//
// VITE_LIVE_UPLOADS is a build-time flag, read by Vite when the bundle is built (or when the dev server starts):
//   unset, empty, 0, false   off, the default. The site serves the recorded demo only: the start screen leads
//                            with "Try the demo drive" and says in one sentence that filming your own device is
//                            not available yet. The consent, capture and upload screens cannot be reached.
//   1, true                  on. The start screen also offers "Film your own device", as it did before the flag.
// It is off by default because a job from someone's own video cannot finish while pipeline stages are stand-ins
// (backend/README.md, "Not built yet"). Turn it on with `VITE_LIVE_UPLOADS=1 npm run build` or `... npx vite`.

/** Where the "film your own device" path is before an upload begins. */
export type OwnStep = "start" | "consent" | "capture";

export function liveUploads(env: { VITE_LIVE_UPLOADS?: string }): boolean {
  const value = env.VITE_LIVE_UPLOADS?.trim().toLowerCase();
  return value === "1" || value === "true";
}

/** The flag as this bundle was built. */
export const LIVE_UPLOADS = liveUploads(import.meta.env);

/** One sentence, shown in place of the "Film your own device" card while the flag is off. */
export const OWN_UNAVAILABLE =
  "Filming your own device is not available yet: parts of the pipeline are still stand-ins, so a job from your own video cannot finish.";

/** The own-device step the app shows when asked for `wanted`: with the flag off it stays on the start screen. */
export function ownStep(live: boolean, wanted: OwnStep): OwnStep {
  return live ? wanted : "start";
}
