// README screenshots (`make screenshots`, or `npm run screenshots` here): not a test suite.
// Uses the same throwaway compose stack, global setup, teardown and guard as the E2E tests,
// fills it with demo data and writes PNGs to screenshots/ in the repo root. Not run in CI.
import { defineConfig, devices } from "@playwright/test";
import { BASE_URL } from "./support/env";

export default defineConfig({
  testDir: "./screenshots",
  testMatch: "**/*.screenshots.ts",
  workers: 1,
  fullyParallel: false,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [["list"]],
  outputDir: "./test-results/screenshots",
  globalSetup: "./support/global-setup.ts",
  globalTeardown: "./support/global-teardown.ts",
  use: {
    baseURL: BASE_URL,
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        // One size for every screenshot, at 2x so they stay sharp on high-density screens.
        viewport: { width: 1200, height: 860 },
        deviceScaleFactor: 2,
        colorScheme: "light",
        locale: "en-US",
        // A fixed zone, so the dashboard week is the same wherever the script runs.
        timezoneId: "Europe/Berlin",
      },
    },
  ],
});
