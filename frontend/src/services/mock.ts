// In-memory mock backend. Persists to localStorage in the browser when available.
import {
  isBlank,
  isComplete,
  isDue,
  nextSchedule,
  scheduleOnMeaningChange,
  DAY_MS,
} from "./scheduler";
import {
  NotFoundError,
  ValidationError,
  type EntryInput,
  type ReviewEvent,
  type VocabService,
  type VocabularyEntry,
} from "./types";

interface State {
  entries: VocabularyEntry[];
  events: ReviewEvent[];
}

export interface MockOptions {
  now?: () => Date;
  storageKey?: string | null;
  seed?: boolean;
  latencyMs?: number;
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
    { id: "ev-1", vocabulary_entry_id: "seed-3", reviewed_at: iso(-1), result: "remembered", previous_interval_days: 1, next_interval_days: 3 },
    { id: "ev-2", vocabulary_entry_id: "seed-1", reviewed_at: iso(-3), result: "again", previous_interval_days: 1, next_interval_days: 1 },
    { id: "ev-3", vocabulary_entry_id: "seed-2", reviewed_at: iso(-3), result: "again", previous_interval_days: 1, next_interval_days: 1 },
  ];
  return { entries, events };
}

export function createMockService(options: MockOptions = {}): VocabService {
  const now = options.now ?? (() => new Date());
  const key = options.storageKey ?? null;
  const latency = options.latencyMs ?? 0;
  const storage = key && typeof window !== "undefined" ? window.localStorage : null;

  let state: State = { entries: [], events: [] };
  const stored = storage?.getItem(key!);
  if (stored) state = JSON.parse(stored);
  else if (options.seed) state = seedState(now());

  const save = () => storage?.setItem(key!, JSON.stringify(state));
  const delay = <T>(v: T): Promise<T> =>
    new Promise((r) => (latency ? setTimeout(() => r(structuredClone(v)), latency) : r(structuredClone(v))));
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
        .filter((e) => !q || e.term.toLowerCase().includes(q) || (e.meaning ?? "").toLowerCase().includes(q))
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
      save();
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
      save();
      return delay(e);
    },
    async deleteEntry(id) {
      find(id);
      state.entries = state.entries.filter((e) => e.id !== id);
      // Cascade: review history is not retained after deletion.
      state.events = state.events.filter((ev) => ev.vocabulary_entry_id !== id);
      save();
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
      save();
      return delay(e);
    },
    async listReviewEvents(entryId) {
      return delay(state.events.filter((ev) => !entryId || ev.vocabulary_entry_id === entryId));
    },
    async getDashboardStats() {
      const t = now();
      const days = Array.from({ length: 7 }, (_, i) => localDay(new Date(t.getTime() - (6 - i) * DAY_MS)));
      const counts = new Map(days.map((d) => [d, 0]));
      for (const ev of state.events) {
        const d = localDay(new Date(ev.reviewed_at));
        if (counts.has(d)) counts.set(d, counts.get(d)! + 1);
      }
      const weeklyActivity = days.map((date) => ({ date, count: counts.get(date)! }));
      // A word reviewed several times this week still counts once.
      const reviewedThisWeek = new Set(
        state.events.filter((ev) => counts.has(localDay(new Date(ev.reviewed_at)))).map((ev) => ev.vocabulary_entry_id),
      ).size;
      return delay({
        total_entries: state.entries.length,
        reviewed_this_week: reviewedThisWeek,
        weekly_activity: weeklyActivity,
      });
    },
  };
}
