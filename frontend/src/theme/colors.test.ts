import { describe, expect, it } from "vitest";

import tailwindConfig from "../../tailwind.config";
import { colors, contrastPairs, contrastRatio, fontFamilySans } from "./colors";

describe("contrastRatio", () => {
  it("gives 21:1 for black on white and 1:1 for a colour on itself", () => {
    expect(contrastRatio("#000000", "#ffffff")).toBeCloseTo(21, 1);
    expect(contrastRatio("#2f5a46", "#2f5a46")).toBeCloseTo(1, 5);
  });

  it("is symmetric in its arguments", () => {
    expect(contrastRatio("#ffffff", "#78716c")).toBeCloseTo(contrastRatio("#78716c", "#ffffff"), 5);
  });

  it("rejects a colour that is not a 6-digit hex value", () => {
    expect(() => contrastRatio("red", "#ffffff")).toThrow(/hex/);
  });
});

describe("colour tokens (NFR3.6)", () => {
  it("lists the pairs the UI uses", () => {
    expect(contrastPairs.length).toBeGreaterThanOrEqual(8);
  });

  it.each(contrastPairs)("$name reaches $min:1", ({ fg, bg, min }) => {
    expect(contrastRatio(fg, bg)).toBeGreaterThanOrEqual(min);
  });

  it("uses only 4.5 (text) or 3 (large text and UI parts) as the floor", () => {
    for (const pair of contrastPairs) expect([3, 4.5]).toContain(pair.min);
  });
});

describe("Tailwind theme reads the tokens", () => {
  const extend = tailwindConfig.theme?.extend as Record<string, unknown>;

  it("takes its colours from colors.ts", () => {
    expect(extend.colors).toEqual(colors);
  });

  it("starts fontFamily.sans with Inter, then the fallback stack (BR4.1)", () => {
    const sans = (extend.fontFamily as { sans: string[] }).sans;
    expect(sans).toEqual(fontFamilySans);
    expect(sans).toEqual([
      "Inter",
      "system-ui",
      "-apple-system",
      '"Segoe UI"',
      "Roboto",
      "sans-serif",
    ]);
  });
});
