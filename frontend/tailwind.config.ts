import type { Config } from "tailwindcss";

import { colors, fontFamilySans } from "./src/theme/colors";

// Colours and the font stack come from src/theme/colors.ts, the file the contrast test checks.
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors,
      fontFamily: {
        sans: fontFamilySans,
      },
    },
  },
  plugins: [],
} satisfies Config;
