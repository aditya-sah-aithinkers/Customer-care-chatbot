// axe configured for jsdom: the colour-contrast rule is off because jsdom cannot compute
// colours. Contrast is checked instead by src/theme/colors.test.ts on the token pairs.
import { configureAxe } from "vitest-axe";

export const axe = configureAxe({
  rules: {
    "color-contrast": { enabled: false },
  },
});
