import { describe, expect, it } from "vitest";
import { readRepo } from "./test/fixtures";
import { ACCENT, BACKGROUND, channels } from "./theme";

type Rgba = [number, number, number, number];

/** The custom properties of the first :root block of style.css. */
function tokens(): Map<string, string> {
  const css = readRepo("web/src/style.css").toString("utf8");
  const root = /:root\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";
  return new Map([...root.matchAll(/--([\w-]+):\s*([^;]+);/g)].map((match) => [match[1]!, match[2]!.trim()]));
}

const TOKENS = tokens();

/** A colour token, "#rrggbb" or "rgb(r g b / a%)", as 0..255 channels and an alpha of 0..1. */
function colour(name: string): Rgba {
  const value = TOKENS.get(name);
  if (!value) throw new Error(`style.css has no --${name}`);
  if (value.startsWith("#")) return [...channels(value), 1];
  const match = /^rgb\((\d+) (\d+) (\d+) \/ ([\d.]+)%\)$/.exec(value);
  if (!match) throw new Error(`--${name} is neither #rrggbb nor rgb(r g b / a%): ${value}`);
  return [Number(match[1]), Number(match[2]), Number(match[3]), Number(match[4]) / 100];
}

/** `top` painted over the opaque `under`. */
function over(top: Rgba, under: Rgba): Rgba {
  const [r, g, b, a] = top;
  return [r * a + under[0] * (1 - a), g * a + under[1] * (1 - a), b * a + under[2] * (1 - a), 1];
}

/** An sRGB channel of 0..255 as linear light of 0..1. */
function linear(value: number): number {
  const c = value / 255;
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

/** WCAG 2 relative luminance. */
function luminance([r, g, b]: Rgba): number {
  return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b);
}

function contrast(a: Rgba, b: Rgba): number {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
  return (light + 0.05) / (dark + 0.05);
}

/** CIE L*a*b* under D65, for how far apart two colours look. */
function lab(rgb: Rgba): [number, number, number] {
  const [r, g, b] = [linear(rgb[0]), linear(rgb[1]), linear(rgb[2])];
  const f = (t: number) => (t > 216 / 24389 ? Math.cbrt(t) : ((24389 / 27) * t + 16) / 116);
  const x = f((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047);
  const y = f(0.2126 * r + 0.7152 * g + 0.0722 * b);
  const z = f((0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883);
  return [116 * y - 16, 500 * (x - y), 200 * (y - z)];
}

function distance(a: Rgba, b: Rgba): number {
  const [p, q] = [lab(a), lab(b)];
  return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]);
}

describe("the colours the 3D view paints itself", () => {
  it("are the stylesheet's --bg and --accent", () => {
    expect(TOKENS.get("bg")?.toLowerCase()).toBe(BACKGROUND);
    expect(TOKENS.get("accent")?.toLowerCase()).toBe(ACCENT);
  });
});

describe("text on the blueprint's surfaces", () => {
  // Each text colour, and every surface it is drawn on somewhere in style.css.
  const pairs: [string, string[]][] = [
    ["text", ["bg", "surface", "surface-2", "surface-3", "warn-soft", "bad-soft"]],
    ["muted", ["bg", "surface", "surface-2", "surface-3"]],
    ["accent-text", ["accent", "accent-hover"]],
    ["accent", ["bg", "surface", "surface-2"]],
    ["good", ["bg", "surface", "surface-2"]],
    ["warn", ["bg", "surface", "surface-2"]],
    ["bad", ["bg", "surface", "surface-2", "bad-soft"]],
  ];
  for (const [text, surfaces] of pairs) {
    for (const surface of surfaces) {
      it(`--${text} on --${surface} reaches 4.5:1`, () => {
        expect(contrast(colour(text), colour(surface))).toBeGreaterThanOrEqual(4.5);
      });
    }
  }

  // A problem, a note or a label can sit straight on the page, over the grid; the lightest spot of the paper is
  // where a 60px line and a 12px line cross.
  it("still reaches 4.5:1 where both grid lines cross on the page", () => {
    const paper = over(colour("grid-fine"), over(colour("grid"), colour("bg")));
    for (const text of ["text", "muted", "accent", "good", "warn", "bad"]) {
      expect(contrast(colour(text), paper), text).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("keeps the edge of a control at 3:1 against the surfaces it sits on", () => {
    for (const surface of ["bg", "surface", "surface-2"]) {
      const under = colour(surface);
      expect(contrast(over(colour("line-strong"), under), under), surface).toBeGreaterThanOrEqual(3);
    }
  });
});

describe("the state colours", () => {
  it("tell a warning apart from the accent and from a problem", () => {
    // About 2.3 is the smallest difference the eye notices; these are kept far above it.
    expect(distance(colour("warn"), colour("accent"))).toBeGreaterThan(30);
    expect(distance(colour("warn"), colour("bad"))).toBeGreaterThan(30);
    expect(distance(colour("good"), colour("accent"))).toBeGreaterThan(30);
  });
});
