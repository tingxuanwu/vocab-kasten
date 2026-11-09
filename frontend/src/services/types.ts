// Domain types and the single service contract every backend call goes through.

export type ReviewResult = "again" | "remembered";

export interface VocabularyEntry {
  id: string;
  term: string;
  meaning: string | null;
  explanation: string | null;
  example_sentence: string | null;
  example_translation: string | null;
  created_at: string;
  updated_at: string;
  next_review_at: string | null;
  interval_days: number | null;
  consecutive_remembered: number;
}

export interface ReviewEvent {
  id: string;
  vocabulary_entry_id: string;
  reviewed_at: string;
  result: ReviewResult;
  previous_interval_days: number | null;
  next_interval_days: number;
}

export interface EntryInput {
  term: string;
  meaning?: string | null;
  explanation?: string | null;
  example_sentence?: string | null;
  example_translation?: string | null;
}

export interface DashboardStats {
  total_entries: number;
  reviewed_this_week: number;
  /** Current calendar week, Monday to Sunday, in the browser's time zone. date = YYYY-MM-DD (local). */
  weekly_activity: { date: string; count: number }[];
}

export interface VocabService {
  listEntries(search?: string): Promise<VocabularyEntry[]>;
  getEntry(id: string): Promise<VocabularyEntry | null>;
  createEntry(input: EntryInput): Promise<VocabularyEntry>;
  updateEntry(id: string, input: EntryInput): Promise<VocabularyEntry>;
  /** Deletes the entry and cascades to all of its review events. */
  deleteEntry(id: string): Promise<void>;
  getReviewQueue(): Promise<VocabularyEntry[]>;
  submitReview(id: string, result: ReviewResult): Promise<VocabularyEntry>;
  listReviewEvents(entryId?: string): Promise<ReviewEvent[]>;
  getDashboardStats(): Promise<DashboardStats>;
}

export class ValidationError extends Error {}
export class NotFoundError extends Error {}
