// Deterministic spaced-repetition rules (pure, independently testable).
import type { ReviewResult, VocabularyEntry } from "./types";

export const DAY_MS = 24 * 60 * 60 * 1000;
const REMEMBERED_INTERVALS = [3, 7, 14, 30];

export function isBlank(v: string | null | undefined): boolean {
  return v == null || v.trim() === "";
}

export function isComplete(e: Pick<VocabularyEntry, "meaning">): boolean {
  return !isBlank(e.meaning);
}

export function isDue(e: VocabularyEntry, now: Date): boolean {
  return isComplete(e) && e.next_review_at != null && new Date(e.next_review_at) <= now;
}

export function addDays(date: Date, days: number): string {
  return new Date(date.getTime() + days * DAY_MS).toISOString();
}

/** Interval after the Nth consecutive Remembered (1-based). */
export function rememberedInterval(consecutive: number): number {
  return REMEMBERED_INTERVALS[Math.min(consecutive, REMEMBERED_INTERVALS.length) - 1] ?? 30;
}

export function nextSchedule(
  consecutive: number,
  result: ReviewResult,
  now: Date,
): { consecutive_remembered: number; interval_days: number; next_review_at: string } {
  if (result === "again") {
    return { consecutive_remembered: 0, interval_days: 1, next_review_at: addDays(now, 1) };
  }
  const c = consecutive + 1;
  const interval = rememberedInterval(c);
  return { consecutive_remembered: c, interval_days: interval, next_review_at: addDays(now, interval) };
}

/** Scheduling fields for a newly complete / newly incomplete entry. */
export function scheduleOnMeaningChange(
  wasComplete: boolean,
  nowComplete: boolean,
  now: Date,
): Partial<VocabularyEntry> | null {
  if (!wasComplete && nowComplete)
    return { interval_days: 1, consecutive_remembered: 0, next_review_at: addDays(now, 1) };
  if (wasComplete && !nowComplete)
    return { interval_days: null, consecutive_remembered: 0, next_review_at: null };
  return null;
}
