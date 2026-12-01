import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { liveUploads, OWN_UNAVAILABLE, ownStep } from "./start";
import { StartScreen } from "./StartScreen";

function startMarkup(live: boolean): string {
  return renderToStaticMarkup(
    createElement(StartScreen, {
      liveUploads: live,
      onStart: () => {},
      onOwn: () => {},
      busy: false,
      problem: null,
      saved: null,
      onReopen: () => {},
      onDiscardSaved: () => {},
    }),
  );
}

/** The text of every button on the screen, in order. */
function buttons(markup: string): string[] {
  return [...markup.matchAll(/<button[^>]*>(.*?)<\/button>/g)].map((match) => match[1] ?? "");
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

  it("offers the demo drive as its only button", () => {
    expect(buttons(markup)).toEqual(["Try the demo drive"]);
  });

  it("says in one sentence that filming your own device is not available yet", () => {
    expect(markup).toContain(OWN_UNAVAILABLE);
    expect(OWN_UNAVAILABLE).toMatch(/^Filming your own device is not available yet/);
    expect(OWN_UNAVAILABLE.match(/[.!?]/g)).toHaveLength(1);
  });

  it("calls the demo a recorded demo and keeps the picture's AI label", () => {
    expect(markup).toContain("Recorded demo");
    expect(markup).toContain("Illustration made with an AI image model");
  });
});

describe("the start screen with live uploads on", () => {
  const markup = startMarkup(true);

  it("offers the demo drive first, then filming your own device", () => {
    expect(buttons(markup)).toEqual(["Try the demo drive", "Film your own device"]);
  });

  it("does not say that filming is unavailable", () => {
    expect(markup).not.toContain(OWN_UNAVAILABLE);
  });

  it("still calls the demo a recorded demo and keeps the picture's AI label", () => {
    expect(markup).toContain("Recorded demo");
    expect(markup).toContain("Illustration made with an AI image model");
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
