// Where the E2E stack listens and where the run keeps its clock file. Imported by
// playwright.config.ts, global setup and teardown, and the helpers, so all use the same values.
//
// The suite runs only against its own throwaway compose stack (project vocabkasten-e2e,
// integration/stack.py). There is deliberately no setting for the URL or host: only the port can
// change (VOCABKASTEN_E2E_PORT, default 18100), and the host is always 127.0.0.1. Not a host name,
// which can resolve to ::1 while the port is published on 127.0.0.1 only.
import { join } from "node:path";

/** The port variable. integration/stack.py reads the same one and refuses 8000. */
export const PORT_ENV = "VOCABKASTEN_E2E_PORT";
const DEFAULT_PORT = "18100";

export const PORT = process.env[PORT_ENV]?.trim() || DEFAULT_PORT;
/** The one base URL: the pages (use.baseURL) and the `api` fixture both use it. */
export const BASE_URL = `http://127.0.0.1:${PORT}`;

/** The repo root and the command that drives integration/stack.py. */
export const REPO_ROOT = join(import.meta.dirname, "..", "..");
export const STACK_NAME = "e2e";

// The clock folder: created fresh by global setup before `up` and bind-mounted read-only into the
// app (docker-compose.e2e.yaml). Global setup puts its path here, and Playwright's worker processes
// inherit it.
export const CLOCK_DIR_ENV = "VOCABKASTEN_E2E_CLOCK_DIR";
export const CLOCK_FILE_NAME = "clock-offset";
// Read by the backend's get_now() on every call (backend/app/clock.py). Empty outside a run.
export const CLOCK_OFFSET_FILE = process.env[CLOCK_DIR_ENV]
  ? join(process.env[CLOCK_DIR_ENV], CLOCK_FILE_NAME)
  : "";

// Set by global setup only after it has checked that BASE_URL is the vocabkasten-e2e stack. The
// fixtures refuse to delete entries without it.
export const STACK_CONFIRMED_ENV = "VOCABKASTEN_E2E_STACK_CONFIRMED";

/** Throws unless global setup confirmed that `baseURL` is this run's own E2E stack. */
export function assertStackConfirmed(baseURL: string | undefined): void {
  if (process.env[STACK_CONFIRMED_ENV] !== BASE_URL || baseURL !== BASE_URL) {
    throw new Error(
      `Refusing to run: global setup has not confirmed ${baseURL ?? "(no baseURL)"} as the ` +
        `vocabkasten-e2e stack, and every test deletes all entries. Run the suite with ` +
        `\`npm test\` in e2e/ (or \`make test-e2e\`), with globalSetup and use.baseURL as in playwright.config.ts.`,
    );
  }
}
