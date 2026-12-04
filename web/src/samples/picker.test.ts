import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { StartScreen } from "../screens/StartScreen";
import { parseSamples } from "./samples";

const SAMPLES = parseSamples([
  { id: "hdd35", title: "Hard drive into a wall clock", device: "WD5000AAKX hard drive", depth: "manual" },
  { id: "router", title: "Wi-Fi router", device: "TP-Link TL-WR840N", depth: "ideas" },
]);

function markup(problem: string | null): string {
  return renderToStaticMarkup(
    createElement(StartScreen, {
      liveUploads: false,
      onStart: () => {},
      onOwn: () => {},
      busy: false,
      problem,
      saved: null,
      onReopen: () => {},
      onDiscardSaved: () => {},
      samples: SAMPLES,
      onSample: () => {},
    }),
  );
}

describe("a failed start from a sample card", () => {
  it("shows its problem once, beside the cards, as an alert", () => {
    const html = markup("The server is busy. Try again in a minute.");
    const at = html.indexOf("The server is busy.");
    expect(at).toBeGreaterThan(html.indexOf('id="samples"'));
    expect(html.indexOf("The server is busy.", at + 1)).toBe(-1);
    expect(html).toContain('role="alert"');
  });

  it("shows no alert without a problem", () => {
    expect(markup(null)).not.toContain('role="alert"');
  });
});
