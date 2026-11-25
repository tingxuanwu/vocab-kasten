// End-to-end tests (T14, #43): the real frontend, backend and a temporary SQLite database.
// `npm test` here (or `make test-e2e` from the repo root) starts both servers itself.
import { defineConfig, devices } from "@playwright/test";
import { BACKEND_URL, CLOCK_OFFSET_FILE, DATABASE_FILE, FRONTEND_URL } from "./support/env";

export default defineConfig({
  testDir: "./tests",
  // One backend and one database: tests run one at a time, in file order.
  workers: 1,
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [["list"], ["html", { open: "never" }]],
  globalTeardown: "./support/global-teardown.ts",
  use: {
    baseURL: FRONTEND_URL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      name: "backend",
      command: "uv run uvicorn app.main:app --port 8000",
      cwd: "../backend",
      url: `${BACKEND_URL}/api/entries`,
      env: {
        // Four slashes: an absolute path. A new file in this run's temporary folder.
        VOCABKASTEN_DATABASE_URL: `sqlite:///${DATABASE_FILE}`,
        VOCABKASTEN_CLOCK_OFFSET_FILE: CLOCK_OFFSET_FILE,
      },
      // Never reuse a running server: a backend started with `make run` uses the development
      // database, and the reset before each test deletes every entry. A busy port fails the run.
      reuseExistingServer: false,
      timeout: 60_000,
      stdout: "pipe",
      stderr: "pipe",
    },
    {
      name: "frontend",
      // Needs `npm ci` in frontend/ first. Port 8080 is fixed (strictPort) by the Vite config.
      command: "npm run dev",
      cwd: "../frontend",
      url: FRONTEND_URL,
      reuseExistingServer: false,
      timeout: 120_000,
      stdout: "ignore",
      stderr: "pipe",
    },
  ],
});
