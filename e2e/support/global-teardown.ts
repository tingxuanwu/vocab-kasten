// Removes this run's temporary folder (database and clock file) after all tests.
import { rmSync } from "node:fs";
import { E2E_DIR } from "./env";

export default function globalTeardown() {
  rmSync(E2E_DIR, { recursive: true, force: true });
}
