// Removes this run's compose stack (`down -v --remove-orphans` on vocabkasten-e2e) and the clock
// folder after all tests, also after failing tests and Ctrl-C. VOCABKASTEN_E2E_KEEP=1 keeps both
// and prints the command that removes them.
import { CLOCK_DIR_ENV } from "./env";
import { removeStackAndClock, stackInfo } from "./global-setup";

export default function globalTeardown() {
  // Unset when global setup stopped before creating the clock folder, or already cleaned up after
  // a failure (Playwright runs teardown after a failed setup too).
  if (!process.env[CLOCK_DIR_ENV]) return;
  if (!removeStackAndClock(stackInfo())) {
    throw new Error("Could not fully remove the E2E stack; see the message above.");
  }
}
