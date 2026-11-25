// Moves the backend's time through the test-only clock offset file (backend/app/clock.py).
// The backend reads the file on every request, so a change applies to the next request.
// The browser's clock isn't moved.
import { writeFileSync } from "node:fs";
import { CLOCK_OFFSET_FILE } from "./env";

let currentOffsetSeconds = 0;

export function setClockOffset(seconds: number): void {
  if (!Number.isInteger(seconds) || seconds < 0) {
    throw new Error(`The clock offset must be a whole number of seconds >= 0, got ${seconds}`);
  }
  writeFileSync(CLOCK_OFFSET_FILE, String(seconds));
  currentOffsetSeconds = seconds;
}

/** Moves the backend's clock this many hours ahead of the real time. */
export function moveClockForwardHours(hours: number): void {
  setClockOffset(hours * 3600);
}

export function resetClock(): void {
  setClockOffset(0);
}

/** The backend's "now" as the test sees it: the real time plus the current offset. */
export function backendNow(): Date {
  return new Date(Date.now() + currentOffsetSeconds * 1000);
}
