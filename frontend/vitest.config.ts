import { defineConfig, mergeConfig } from "vitest/config";

import viteConfig from "./vite.config";

// Vitest shares Vite's config (plugins, aliases); tests run in jsdom with jest-dom matchers.
export default mergeConfig(
  viteConfig,
  defineConfig({
    test: {
      environment: "jsdom",
      setupFiles: ["./src/test/setup.ts"],
      include: ["src/**/*.test.{ts,tsx}"],
      restoreMocks: true,
      coverage: {
        provider: "v8",
        reporter: ["text", "cobertura"],
        reportsDirectory: "./coverage",
        include: ["src/**/*.{ts,tsx}"],
        exclude: ["src/**/*.test.{ts,tsx}", "src/test/**", "src/vite-env.d.ts"],
      },
    },
  }),
);
