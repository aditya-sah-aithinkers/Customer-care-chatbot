// Colour and font tokens: the single source read by tailwind.config.ts and checked by
// colors.test.ts (WCAG 2.1 AA: 4.5:1 for text, 3:1 for large text and UI parts).

export const colors = {
  brand: {
    DEFAULT: "#2f5a46",
    hover: "#254939",
    soft: "#eef4f0",
  },
  ink: {
    DEFAULT: "#1c1917",
    muted: "#57534e",
    // stone-500: the lightest grey that still reaches 4.5:1 on white and the page background.
    subtle: "#78716c",
  },
  surface: {
    DEFAULT: "#ffffff",
    page: "#fafaf9",
  },
  // Input borders are UI parts: 3:1 against white (stone-300 was about 1.5:1).
  field: "#8a8380",
  danger: {
    DEFAULT: "#991b1b",
    soft: "#fef2f2",
  },
} as const;

/** Visible keyboard focus for every control (BR5.1): a 2px brand ring, 3:1 on white and page. */
export const focusRing =
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand focus-visible:ring-offset-2";

export const fontFamilySans = [
  "Inter",
  "system-ui",
  "-apple-system",
  '"Segoe UI"',
  "Roboto",
  "sans-serif",
];

export interface ContrastPair {
  name: string;
  fg: string;
  bg: string;
  min: 3 | 4.5;
}

export const contrastPairs: ContrastPair[] = [
  { name: "body text on white", fg: colors.ink.DEFAULT, bg: colors.surface.DEFAULT, min: 4.5 },
  { name: "body text on page", fg: colors.ink.DEFAULT, bg: colors.surface.page, min: 4.5 },
  { name: "muted text on white", fg: colors.ink.muted, bg: colors.surface.DEFAULT, min: 4.5 },
  { name: "muted text on page", fg: colors.ink.muted, bg: colors.surface.page, min: 4.5 },
  { name: "subtle text on white", fg: colors.ink.subtle, bg: colors.surface.DEFAULT, min: 4.5 },
  { name: "subtle text on page", fg: colors.ink.subtle, bg: colors.surface.page, min: 4.5 },
  { name: "white on brand (user bubble, Send)", fg: "#ffffff", bg: colors.brand.DEFAULT, min: 4.5 },
  { name: "white on brand hover", fg: "#ffffff", bg: colors.brand.hover, min: 4.5 },
  { name: "brand text on brand soft", fg: colors.brand.DEFAULT, bg: colors.brand.soft, min: 4.5 },
  { name: "brand text on white", fg: colors.brand.DEFAULT, bg: colors.surface.DEFAULT, min: 4.5 },
  {
    name: "error text on error background",
    fg: colors.danger.DEFAULT,
    bg: colors.danger.soft,
    min: 4.5,
  },
  { name: "field border on white", fg: colors.field, bg: colors.surface.DEFAULT, min: 3 },
  { name: "focus ring on white", fg: colors.brand.DEFAULT, bg: colors.surface.DEFAULT, min: 3 },
  { name: "focus ring on page", fg: colors.brand.DEFAULT, bg: colors.surface.page, min: 3 },
];

function channel(value: number): number {
  const c = value / 255;
  return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

function luminance(hex: string): number {
  const match = /^#([0-9a-f]{6})$/i.exec(hex);
  if (!match) throw new Error(`Expected a 6-digit hex colour, got "${hex}"`);
  const n = parseInt(match[1], 16);
  return (
    0.2126 * channel((n >> 16) & 255) + 0.7152 * channel((n >> 8) & 255) + 0.0722 * channel(n & 255)
  );
}

/** WCAG 2.1 contrast ratio between two hex colours (1 to 21). */
export function contrastRatio(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}
