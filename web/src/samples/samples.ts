// The sample videos on the start screen: what GET /api/samples answers, checked, plus the covers we ship.
// No React, so it is tested on its own.

/** How far a sample's recorded run goes: the full 3D manual, or the parts and build ideas only. */
export type Depth = "manual" | "ideas";

export interface Sample {
  id: string;
  title: string;
  /** The device's own name, as on its label (for example "TP-Link TL-WR840N"). */
  device: string;
  /** A real frame from the clip, cropped 4:3; label text with serial numbers is blurred. */
  poster_url: string;
  /** The clip itself; shown muted on hover. Optional. */
  clip_url?: string;
  depth: Depth;
}

/** The covers in web/public/samples, by a word that appears in a sample's id or device. Used when the API gives none. */
const POSTERS: readonly [RegExp, string][] = [
  [/hdd_?25|2\.5|st250/i, "/samples/hdd25.jpg"],
  [/hdd|hard.?drive|wd5000/i, "/samples/hdd35.jpg"],
  [/router|wr840/i, "/samples/router.jpg"],
  [/mouse|b170/i, "/samples/mouse.jpg"],
  [/controller|gamepad|gc30/i, "/samples/controller.jpg"],
  [/dvd|gp60/i, "/samples/dvd.jpg"],
];

/** Whose video each shipped cover is a frame of (all CC BY on YouTube; assets/ASSETS.md lists the links). */
export const POSTER_CREDIT: Readonly<Record<string, string>> = {
  "/samples/hdd35.jpg": "Tek4You",
  "/samples/router.jpg": "Jaybon Sapilan",
  "/samples/mouse.jpg": "Out of the BOX UNBOXING",
  "/samples/controller.jpg": "Angry Canadian Gamer",
  "/samples/hdd25.jpg": "Mostly Helpful",
  "/samples/dvd.jpg": "Carlos Mikael",
};

export function fallbackPoster(id: string, device: string): string | undefined {
  const key = `${id} ${device}`;
  return POSTERS.find(([pattern]) => pattern.test(key))?.[1];
}

/** The list the backend is to serve, as the client expects it; used by the dev-only `?samples=mock` view. */
export const MOCK_SAMPLES: readonly unknown[] = [
  { id: "hdd_demo", title: "Hard drive into a wall clock", device: "WD5000AAKX hard drive", depth: "manual" },
  { id: "router", title: "Wi-Fi router", device: "TP-Link TL-WR840N", depth: "ideas" },
  { id: "mouse", title: "Wireless mouse", device: "Logitech B170", depth: "ideas" },
  { id: "controller", title: "Game controller", device: "MSI GC30 V2", depth: "ideas" },
  { id: "hdd25", title: "Laptop hard drive", device: "Seagate ST250LM004", depth: "ideas" },
  { id: "dvd", title: "Slim DVD writer", device: "LG GP60NS50", depth: "ideas" },
];

/** What a card says about how far the run goes. */
export const DEPTH_TEXT: Record<Depth, string> = {
  manual: "Parts, safety, build ideas and the full 3D manual",
  ideas: "Parts, safety and build ideas. The 3D manual covers hard drives for now.",
};

const text = (value: unknown): string | undefined =>
  typeof value === "string" && value.trim() ? value.trim() : undefined;

/**
 * The samples from an API answer, keeping only well-formed entries; null when the answer is not a list (no
 * endpoint yet) or holds fewer than two samples, so the start screen falls back to its one "Try the recorded
 * demo" button: a picker with one card is that button with more words.
 */
export function parseSamples(data: unknown): Sample[] | null {
  if (!Array.isArray(data)) return null;
  const samples: Sample[] = [];
  for (const item of data) {
    if (typeof item !== "object" || item === null) continue;
    const entry = item as Record<string, unknown>;
    const id = text(entry.id);
    const device = text(entry.device) ?? text(entry.title);
    if (!id || !device) continue;
    const poster = text(entry.poster_url) ?? fallbackPoster(id, device);
    if (!poster) continue;
    samples.push({
      id,
      title: text(entry.title) ?? device,
      device,
      poster_url: poster,
      clip_url: text(entry.clip_url),
      depth: entry.depth === "manual" ? "manual" : "ideas",
    });
  }
  return samples.length > 1 ? samples : null;
}
