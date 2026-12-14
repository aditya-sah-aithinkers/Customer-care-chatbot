// Vitest setup: jest-dom matchers (toBeInTheDocument, toHaveValue, ...) for every test file,
// the vitest-axe matcher (toHaveNoViolations), and React Testing Library cleanup after each
// test. RTL only registers its own cleanup when test globals are on; this project imports
// describe/it/expect explicitly, so it is done here.
import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, expect } from "vitest";
import type { AxeMatchers } from "vitest-axe/matchers";
import * as axeMatchers from "vitest-axe/matchers";

expect.extend(axeMatchers);

// vitest-axe 0.1 types the matcher on the legacy `Vi` namespace; register it on vitest's own
// Assertion interface so `expect(results).toHaveNoViolations()` type-checks.
declare module "vitest" {
  // eslint-disable-next-line @typescript-eslint/no-empty-object-type, @typescript-eslint/no-unused-vars
  interface Assertion<R, T> extends AxeMatchers {}
  // eslint-disable-next-line @typescript-eslint/no-empty-object-type
  interface AsymmetricMatchersContaining extends AxeMatchers {}
}

afterEach(() => {
  cleanup();
});
