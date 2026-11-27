// End-to-end tests (T14, #43; compose stack #56): the built image with the frontend, on PostgreSQL,
// in this run's own compose stack (project vocabkasten-e2e, integration/stack.py).
// `npm test` here (or `make test-e2e` from the repo root) starts the stack in global setup and
// always removes it in global teardown.
import { defineConfig, devices } from "@playwright/test";
import { BASE_URL } from "./support/env";

export default defineConfig({
  testDir: "./tests",
  // One app and one database: tests run one at a time, in file order.
  workers: 1,
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [["list"], ["html", { open: "never" }]],
  globalSetup: "./support/global-setup.ts",
  globalTeardown: "./support/global-teardown.ts",
  use: {
    // The app serves the pages and /api from one origin, so pages and the `api` fixture share it.
    baseURL: BASE_URL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
