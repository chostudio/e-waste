// The failed screen shows the stored error as it is (web-client requirement 3). One case gets a plain sentence
// above it: a replay that found no fixture, which is what every uploaded video meets while no live model is set
// up (backend/README.md, "Not built yet").

const MISSING_FIXTURE = "no fixture for stage";

export function failureNote(error: string | undefined): string | null {
  if (!error?.startsWith(MISSING_FIXTURE)) return null;
  return "Live model access is not set up yet, so the app cannot identify a device from your own video.";
}
