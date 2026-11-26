// Seeds and reads data through the public API (openapi.yaml), never the SQLite file.
import { expect, type APIRequestContext } from "@playwright/test";

export type Entry = {
  id: string;
  term: string;
  meaning: string | null;
  interval_days: number | null;
  next_review_at: string | null;
};

export class Api {
  constructor(private readonly request: APIRequestContext) {}

  async createEntry(fields: { term: string; meaning?: string }): Promise<Entry> {
    const response = await this.request.post("/api/entries", { data: fields });
    expect(response.status(), await response.text()).toBe(201);
    return response.json();
  }

  async getEntry(id: string): Promise<Entry> {
    const response = await this.request.get(`/api/entries/${id}`);
    expect(response.status(), await response.text()).toBe(200);
    return response.json();
  }

  async submitReview(id: string, result: "again" | "remembered"): Promise<void> {
    const response = await this.request.post(`/api/entries/${id}/reviews`, { data: { result } });
    expect(response.ok(), await response.text()).toBe(true);
  }

  /** Deletes every entry. Their review events go with them (ON DELETE CASCADE). */
  async deleteAllEntries(): Promise<void> {
    const response = await this.request.get("/api/entries");
    expect(response.status(), await response.text()).toBe(200);
    const entries: Entry[] = await response.json();
    for (const entry of entries) {
      const deleted = await this.request.delete(`/api/entries/${entry.id}`);
      expect(deleted.status(), await deleted.text()).toBe(204);
    }
  }
}
