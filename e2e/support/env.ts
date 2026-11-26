// Where the E2E servers listen and where the test run keeps its files.
// Imported by playwright.config.ts and by the helpers, so both use the same paths.
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

export const BACKEND_URL = "http://localhost:8000";
// The frontend dev server forwards /api to BACKEND_URL (frontend/vite.config.ts).
export const FRONTEND_URL = "http://localhost:8080";

// Playwright loads the config again in every worker process. A plain mkdtempSync would give
// each process its own folder, so the tests would write a clock file the backend never reads.
// The first process creates the folder and the others inherit its path through the environment.
process.env.VOCABKASTEN_E2E_DIR ??= mkdtempSync(join(tmpdir(), "vocabkasten-e2e-"));

export const E2E_DIR = process.env.VOCABKASTEN_E2E_DIR;
// A new, empty database for this run. Never backend/data/vocabkasten.db.
export const DATABASE_FILE = join(E2E_DIR, "e2e.db");
// Read by the backend's get_now() on every call (backend/app/clock.py).
export const CLOCK_OFFSET_FILE = join(E2E_DIR, "clock-offset");
