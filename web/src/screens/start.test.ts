import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { SavedJob } from "../api/saved";
import { DEMO_REPLAYS, liveUploads, OWN_UNAVAILABLE, ownStep } from "./start";
import { StartScreen } from "./StartScreen";

function startMarkup(
  live: boolean,
  { busy = false, saved = null }: { busy?: boolean; saved?: SavedJob | null } = {},
): string {
  return renderToStaticMarkup(
    createElement(StartScreen, {
      liveUploads: live,
      onStart: () => {},
      onOwn: () => {},
      busy,
      problem: null,
      saved,
      onReopen: () => {},
      onDiscardSaved: () => {},
    }),
  );
}

interface Button {
  text: string;
  primary: boolean;
  disabled: boolean;
}

/** Every button on the screen, in order. */
function buttons(markup: string): Button[] {
  return [...markup.matchAll(/<button([^>]*)>(.*?)<\/button>/g)].map((match) => {
    const attributes = match[1] ?? "";
    const classes = /class="([^"]*)"/.exec(attributes)?.[1]?.split(" ") ?? [];
    return { text: match[2] ?? "", primary: classes.includes("primary"), disabled: /\sdisabled=""/.test(attributes) };
  });
}

const texts = (markup: string) => buttons(markup).map((button) => button.text);
const primaries = (markup: string) => buttons(markup).filter((button) => button.primary).map((button) => button.text);

/** The visible text of the first `tag` element whose opening tag contains `marker`. */
function textOf(markup: string, tag: string, marker = ""): string {
  const match = new RegExp(`<${tag}\\b[^>]*${marker}[^>]*>(.*?)</${tag}>`).exec(markup);
  return (match?.[1] ?? "").replace(/<[^>]+>/g, "");
}

describe("the VITE_LIVE_UPLOADS build flag", () => {
  it("is off unless it is set to 1 or true", () => {
    expect(liveUploads({})).toBe(false);
    expect(liveUploads({ VITE_LIVE_UPLOADS: "" })).toBe(false);
    expect(liveUploads({ VITE_LIVE_UPLOADS: "0" })).toBe(false);
    expect(liveUploads({ VITE_LIVE_UPLOADS: "false" })).toBe(false);
    expect(liveUploads({ VITE_LIVE_UPLOADS: "off" })).toBe(false);
  });

  it("is on for 1 and true", () => {
    expect(liveUploads({ VITE_LIVE_UPLOADS: "1" })).toBe(true);
    expect(liveUploads({ VITE_LIVE_UPLOADS: "true" })).toBe(true);
    expect(liveUploads({ VITE_LIVE_UPLOADS: " TRUE " })).toBe(true);
  });
});

describe("the start screen with live uploads off", () => {
  const markup = startMarkup(false);

  it("offers the recorded demo as its only button, and as the primary action", () => {
    expect(texts(markup)).toEqual(["Try the recorded demo"]);
    expect(primaries(markup)).toEqual(["Try the recorded demo"]);
  });

  it("says in one short sentence that filming your own device comes next", () => {
    expect(markup).toContain(OWN_UNAVAILABLE);
    expect(OWN_UNAVAILABLE).toMatch(/^Filming your own device comes in the next version/);
    expect(OWN_UNAVAILABLE.match(/[.!?]/g)).toHaveLength(1);
  });

  it("marks the demo as recorded, beside the sentence that says what it replays", () => {
    expect(markup).toMatch(/Recorded demo<\/span> The demo replays a recorded run/);
    expect(markup).toContain(DEMO_REPLAYS);
  });
});

describe("the start screen with live uploads on", () => {
  const markup = startMarkup(true);

  it("leads with filming your own device, and keeps the recorded demo as a second button", () => {
    expect(texts(markup)).toEqual(["Film your own device", "Try the recorded demo"]);
    expect(primaries(markup)).toEqual(["Film your own device"]);
  });

  it("does not say that filming is unavailable", () => {
    expect(markup).not.toContain(OWN_UNAVAILABLE);
  });

  it("still marks the demo as recorded, beside the sentence that says what it replays", () => {
    expect(markup).toMatch(/Recorded demo<\/span> The demo replays a recorded run/);
    expect(markup).toContain(DEMO_REPLAYS);
  });
});

describe("the start screen's drawing, in either state", () => {
  for (const live of [false, true]) {
    const markup = startMarkup(live);

    it(`shows no picture (live uploads ${live ? "on" : "off"})`, () => {
      expect(markup).not.toMatch(/<img|\.jpg|\.png/);
    });

    it(`names no particular device in its title, lead and view (live uploads ${live ? "on" : "off"})`, () => {
      const general = [textOf(markup, "h1"), textOf(markup, "p", 'class="lead"'), textOf(markup, "figcaption")];
      expect(general[0]).toBe("Give a dead gadget a second life");
      expect(general[2]).toBe("Device: not filmed yet");
      for (const text of general) expect(text).not.toMatch(/drive|disk|clock|platter/i);
    });

    it(`keys five balloons to what the app does with a device (live uploads ${live ? "on" : "off"})`, () => {
      expect(textOf(markup, "section", 'class="drawing-key"')).toBe(
        "What the app does with a device" +
          "1Identifies it from your video" +
          "2Lists its parts" +
          "3Checks the hazards" +
          "4Proposes builds from those parts" +
          "5Shows every step in 3D",
      );
      const balloons = [...markup.matchAll(/<text[^>]*>(\d+)<\/text>/g)].map((match) => match[1]);
      expect(balloons).toEqual(["1", "2", "3", "4", "5"]);
    });
  }
});

describe("the sentence about the demo", () => {
  it("is one sentence that names the recorded hard drive, the clock, and no live model", () => {
    expect(DEMO_REPLAYS).toMatch(/\.$/);
    expect(DEMO_REPLAYS.split(/[.!?](?:\s|$)/).filter(Boolean)).toHaveLength(1);
    expect(DEMO_REPLAYS).toMatch(/recorded/);
    expect(DEMO_REPLAYS).toMatch(/3\.5-inch hard drive/);
    expect(DEMO_REPLAYS).toMatch(/wall clock/);
    expect(DEMO_REPLAYS).toMatch(/no model answers live/);
  });
});

describe("the start screen while something else is going on", () => {
  it("says the demo is starting and disables every start action while it starts", () => {
    for (const live of [false, true]) {
      const all = buttons(startMarkup(live, { busy: true }));
      expect(all.map((button) => button.text)).toContain("Starting...");
      expect(all.every((button) => button.disabled)).toBe(true);
    }
  });

  it("makes reopening a saved job the one primary action, with the start actions disabled", () => {
    for (const live of [false, true]) {
      const markup = startMarkup(live, { saved: { id: "job-1", failed: false } });
      expect(primaries(markup)).toEqual(["Reopen your last job"]);
      const starts = buttons(markup).filter((button) => /recorded demo|your own device/.test(button.text));
      expect(starts).toHaveLength(live ? 2 : 1);
      expect(starts.every((button) => button.disabled && !button.primary)).toBe(true);
    }
  });
});

describe("the own-device step the app may show", () => {
  it("never leaves the start screen while live uploads are off", () => {
    expect(ownStep(false, "consent")).toBe("start");
    expect(ownStep(false, "capture")).toBe("start");
    expect(ownStep(false, "start")).toBe("start");
  });

  it("goes where it is asked while live uploads are on", () => {
    expect(ownStep(true, "consent")).toBe("consent");
    expect(ownStep(true, "capture")).toBe("capture");
    expect(ownStep(true, "start")).toBe("start");
  });
});
