// In-memory test double of the backend for component and service tests. The app itself uses
// the HTTP client (services/index.ts); nothing here is persisted. It keeps a private copy of
// the scheduling rules so an answered card leaves the queue the way it does on the backend,
// which owns and tests those rules (backend/tests/test_scheduling.py).
import {
  isBlank,
  isComplete,
  NotFoundError,
  ValidationError,
  type EntryInput,
  type ReviewEvent,
  type ReviewResult,
  type VocabService,
  type VocabularyEntry,
} from "./types";

const DAY_MS = 24 * 60 * 60 * 1000;
const REMEMBERED_INTERVALS = [3, 7, 14, 30];

function isDue(e: VocabularyEntry, now: Date): boolean {
  return isComplete(e) && e.next_review_at != null && new Date(e.next_review_at) <= now;
}

function addDays(date: Date, days: number): string {
  return new Date(date.getTime() + days * DAY_MS).toISOString();
}

function nextSchedule(
  consecutive: number,
  result: ReviewResult,
  now: Date,
): { consecutive_remembered: number; interval_days: number; next_review_at: string } {
  if (result === "again") {
    return { consecutive_remembered: 0, interval_days: 1, next_review_at: addDays(now, 1) };
  }
  const c = consecutive + 1;
  const interval = REMEMBERED_INTERVALS[Math.min(c, REMEMBERED_INTERVALS.length) - 1] ?? 30;
  return {
    consecutive_remembered: c,
    interval_days: interval,
    next_review_at: addDays(now, interval),
  };
}

/** Scheduling fields for a newly complete / newly incomplete entry. */
function scheduleOnMeaningChange(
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

interface State {
  entries: VocabularyEntry[];
  events: ReviewEvent[];
}

export interface MockOptions {
  now?: () => Date;
  seed?: boolean;
}

const opt = (v: string | null | undefined) => (isBlank(v) ? null : (v as string));
const localDay = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

function seedState(now: Date): State {
  const iso = (offsetDays: number) => new Date(now.getTime() + offsetDays * DAY_MS).toISOString();
  const mk = (
    id: string,
    term: string,
    meaning: string | null,
    extra: Partial<VocabularyEntry> = {},
  ): VocabularyEntry => ({
    id,
    term,
    meaning,
    explanation: null,
    example_sentence: null,
    example_translation: null,
    created_at: iso(-6),
    updated_at: iso(-6),
    next_review_at: meaning ? iso(-1) : null,
    interval_days: meaning ? 1 : null,
    consecutive_remembered: 0,
    ...extra,
  });
  const entries = [
    mk("seed-1", "die Sehnsucht", "longing, yearning", {
      explanation: "A deep, often wistful desire for something absent.",
      example_sentence: "Sie spürte eine tiefe Sehnsucht nach dem Meer.",
      example_translation: "She felt a deep longing for the sea.",
    }),
    mk("seed-2", "gemütlich", "cosy, comfortable", {
      example_sentence: "Das Café ist sehr gemütlich.",
      example_translation: "The café is very cosy.",
    }),
    mk("seed-3", "Feierabend machen", "to finish work for the day", {
      consecutive_remembered: 1,
      interval_days: 3,
      next_review_at: iso(2),
    }),
    mk("seed-4", "die Schadenfreude", null),
    mk("seed-5", "unterwegs", "on the way, out and about"),
  ];
  const events: ReviewEvent[] = [
    {
      id: "ev-1",
      vocabulary_entry_id: "seed-3",
      reviewed_at: iso(-1),
      result: "remembered",
      previous_interval_days: 1,
      next_interval_days: 3,
    },
    {
      id: "ev-2",
      vocabulary_entry_id: "seed-1",
      reviewed_at: iso(-3),
      result: "again",
      previous_interval_days: 1,
      next_interval_days: 1,
    },
    {
      id: "ev-3",
      vocabulary_entry_id: "seed-2",
      reviewed_at: iso(-3),
      result: "again",
      previous_interval_days: 1,
      next_interval_days: 1,
    },
  ];
  return { entries, events };
}

export function createMockService(options: MockOptions = {}): VocabService {
  const now = options.now ?? (() => new Date());
  const state: State = options.seed ? seedState(now()) : { entries: [], events: [] };

  // Callers get copies, as they would from a real backend.
  const delay = <T>(v: T): Promise<T> => Promise.resolve(structuredClone(v));
  const find = (id: string) => {
    const e = state.entries.find((x) => x.id === id);
    if (!e) throw new NotFoundError("Entry not found");
    return e;
  };
  const uid = () => Math.random().toString(36).slice(2) + Date.now().toString(36);

  return {
    async listEntries(search) {
      const q = search?.trim().toLowerCase();
      const list = state.entries
        .filter(
          (e) =>
            !q || e.term.toLowerCase().includes(q) || (e.meaning ?? "").toLowerCase().includes(q),
        )
        .sort((a, b) => b.created_at.localeCompare(a.created_at));
      return delay(list);
    },
    async getEntry(id) {
      return delay(state.entries.find((e) => e.id === id) ?? null);
    },
    async createEntry(input) {
      if (isBlank(input.term)) throw new ValidationError("Term is required");
      const t = now();
      const meaning = opt(input.meaning);
      const entry: VocabularyEntry = {
        id: uid(),
        term: input.term,
        meaning,
        explanation: opt(input.explanation),
        example_sentence: opt(input.example_sentence),
        example_translation: opt(input.example_translation),
        created_at: t.toISOString(),
        updated_at: t.toISOString(),
        next_review_at: null,
        interval_days: null,
        consecutive_remembered: 0,
        ...scheduleOnMeaningChange(false, meaning != null, t),
      };
      state.entries.push(entry);
      return delay(entry);
    },
    async updateEntry(id, input: EntryInput) {
      if (isBlank(input.term)) throw new ValidationError("Term is required");
      const e = find(id);
      const t = now();
      const wasComplete = isComplete(e);
      const meaning = opt(input.meaning);
      Object.assign(e, {
        term: input.term,
        meaning,
        explanation: opt(input.explanation),
        example_sentence: opt(input.example_sentence),
        example_translation: opt(input.example_translation),
        updated_at: t.toISOString(),
        ...scheduleOnMeaningChange(wasComplete, meaning != null, t),
      });
      return delay(e);
    },
    async deleteEntry(id) {
      find(id);
      state.entries = state.entries.filter((e) => e.id !== id);
      // Cascade: review history is not retained after deletion.
      state.events = state.events.filter((ev) => ev.vocabulary_entry_id !== id);
      return delay(undefined);
    },
    async getReviewQueue() {
      const t = now();
      return delay(
        state.entries
          .filter((e) => isDue(e, t))
          .sort((a, b) => a.next_review_at!.localeCompare(b.next_review_at!)),
      );
    },
    async submitReview(id, result) {
      const e = find(id);
      if (!isComplete(e)) throw new ValidationError("Incomplete entries cannot be reviewed");
      const t = now();
      const prev = e.interval_days;
      Object.assign(e, nextSchedule(e.consecutive_remembered, result, t));
      state.events.push({
        id: uid(),
        vocabulary_entry_id: id,
        reviewed_at: t.toISOString(),
        result,
        previous_interval_days: prev,
        next_interval_days: e.interval_days!,
      });
      return delay(e);
    },
    async listReviewEvents(entryId) {
      return delay(state.events.filter((ev) => !entryId || ev.vocabulary_entry_id === entryId));
    },
    async getDashboardStats() {
      // The calendar week, Monday to Sunday in local time, as the backend computes it
      // (openapi.yaml getDashboardStats). Only reviews from Monday to today count.
      const t = now();
      const sinceMonday = (t.getDay() + 6) % 7;
      const days = Array.from({ length: 7 }, (_, i) =>
        localDay(new Date(t.getFullYear(), t.getMonth(), t.getDate() - sinceMonday + i)),
      );
      const today = localDay(t);
      const counts = new Map(days.map((d) => [d, 0]));
      const thisWeek = state.events.filter((ev) => {
        const d = localDay(new Date(ev.reviewed_at));
        return counts.has(d) && d <= today;
      });
      for (const ev of thisWeek) {
        const d = localDay(new Date(ev.reviewed_at));
        counts.set(d, counts.get(d)! + 1);
      }
      return delay({
        total_entries: state.entries.length,
        // A word reviewed several times this week still counts once.
        reviewed_this_week: new Set(thisWeek.map((ev) => ev.vocabulary_entry_id)).size,
        weekly_activity: days.map((date) => ({ date, count: counts.get(date)! })),
      });
    },
  };
}
