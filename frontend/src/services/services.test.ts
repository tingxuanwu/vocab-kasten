import { describe, expect, it } from "vitest";
import { createMockService } from "./mock";
import { nextSchedule, DAY_MS } from "./scheduler";

const T0 = new Date("2026-01-10T12:00:00Z");
function setup() {
  let current = T0;
  const svc = createMockService({ now: () => current });
  return { svc, advance: (days: number) => (current = new Date(current.getTime() + days * DAY_MS)) };
}
const daysFrom = (iso: string | null, from: Date) => (new Date(iso!).getTime() - from.getTime()) / DAY_MS;

describe("scheduler", () => {
  it("Remembered streak gives 3, 7, 14, 30, 30 days", () => {
    let c = 0;
    const got: number[] = [];
    for (let i = 0; i < 5; i++) {
      const s = nextSchedule(c, "remembered", T0);
      c = s.consecutive_remembered;
      got.push(s.interval_days);
    }
    expect(got).toEqual([3, 7, 14, 30, 30]);
  });
  it("Again resets to 1 day and count 0", () => {
    const s = nextSchedule(3, "again", T0);
    expect(s).toMatchObject({ interval_days: 1, consecutive_remembered: 0 });
    expect(daysFrom(s.next_review_at, T0)).toBe(1);
  });
});

describe("mock service", () => {
  it("rejects a blank term", async () => {
    const { svc } = setup();
    await expect(svc.createEntry({ term: "   " })).rejects.toThrow();
  });

  it("saves an entry without meaning as incomplete, excluded from review", async () => {
    const { svc, advance } = setup();
    const e = await svc.createEntry({ term: "Fernweh" });
    expect(e.meaning).toBeNull();
    expect(e.next_review_at).toBeNull();
    advance(5);
    expect(await svc.getReviewQueue()).toHaveLength(0);
    await expect(svc.submitReview(e.id, "remembered")).rejects.toThrow();
  });

  it("adding a meaning schedules the first review one day later", async () => {
    const { svc, advance } = setup();
    const e = await svc.createEntry({ term: "Fernweh" });
    const u = await svc.updateEntry(e.id, { term: "Fernweh", meaning: "wanderlust" });
    expect(u.interval_days).toBe(1);
    expect(daysFrom(u.next_review_at, T0)).toBe(1);
    expect(await svc.getReviewQueue()).toHaveLength(0);
    advance(1);
    expect(await svc.getReviewQueue()).toHaveLength(1);
  });

  it("clearing the meaning makes it incomplete; re-adding restarts at 1 day", async () => {
    const { svc } = setup();
    const e = await svc.createEntry({ term: "Haus", meaning: "house" });
    await svc.submitReview(e.id, "remembered");
    const cleared = await svc.updateEntry(e.id, { term: "Haus", meaning: "  " });
    expect(cleared.meaning).toBeNull();
    expect(cleared.next_review_at).toBeNull();
    const again = await svc.updateEntry(e.id, { term: "Haus", meaning: "house" });
    expect(again.interval_days).toBe(1);
    expect(again.consecutive_remembered).toBe(0);
  });

  it("editing optional fields keeps the schedule", async () => {
    const { svc } = setup();
    const e = await svc.createEntry({ term: "Haus", meaning: "house" });
    const r = await svc.submitReview(e.id, "remembered");
    const u = await svc.updateEntry(e.id, { term: "Haus", meaning: "house", explanation: "a building" });
    expect(u.next_review_at).toBe(r.next_review_at);
    expect(u.interval_days).toBe(3);
  });

  it("records review events with previous and next interval", async () => {
    const { svc } = setup();
    const e = await svc.createEntry({ term: "Haus", meaning: "house" });
    await svc.submitReview(e.id, "remembered");
    await svc.submitReview(e.id, "again");
    const evs = await svc.listReviewEvents(e.id);
    expect(evs.map((x) => [x.result, x.previous_interval_days, x.next_interval_days])).toEqual([
      ["remembered", 1, 3],
      ["again", 3, 1],
    ]);
  });

  it("deleting an entry cascades to its review events", async () => {
    const { svc } = setup();
    const a = await svc.createEntry({ term: "a", meaning: "x" });
    const b = await svc.createEntry({ term: "b", meaning: "y" });
    await svc.submitReview(a.id, "again");
    await svc.submitReview(b.id, "again");
    await svc.deleteEntry(a.id);
    expect(await svc.getEntry(a.id)).toBeNull();
    expect(await svc.listReviewEvents(a.id)).toHaveLength(0);
    expect(await svc.listReviewEvents()).toHaveLength(1);
  });

  it("search is case-insensitive over term and meaning, includes incomplete", async () => {
    const { svc } = setup();
    await svc.createEntry({ term: "Hund", meaning: "dog" });
    await svc.createEntry({ term: "Hundemüde" });
    await svc.createEntry({ term: "Katze", meaning: "cat" });
    expect((await svc.listEntries("hUND")).map((e) => e.term).sort()).toEqual(["Hund", "Hundemüde"]);
    expect((await svc.listEntries("CAT")).map((e) => e.term)).toEqual(["Katze"]);
  });

  it("preserves submitted text without rewriting", async () => {
    const { svc } = setup();
    const e = await svc.createEntry({ term: "  der Weg ", meaning: "the Way" });
    expect(e.term).toBe("  der Weg ");
    expect(e.meaning).toBe("the Way");
  });

  it("dashboard counts reviews over the last 7 days", async () => {
    const { svc, advance } = setup();
    const e = await svc.createEntry({ term: "a", meaning: "x" });
    await svc.submitReview(e.id, "again");
    advance(8);
    await svc.submitReview(e.id, "remembered");
    const s = await svc.getDashboardStats();
    expect(s.total_entries).toBe(1);
    expect(s.reviewed_this_week).toBe(1);
    expect(s.weekly_activity).toHaveLength(7);
    expect(s.weekly_activity[6]?.count).toBe(1);
  });

  it("dashboard counts each word once even when reviewed repeatedly", async () => {
    const { svc } = setup();
    const a = await svc.createEntry({ term: "a", meaning: "x" });
    const b = await svc.createEntry({ term: "b", meaning: "y" });
    await svc.submitReview(a.id, "remembered");
    await svc.submitReview(a.id, "remembered");
    await svc.submitReview(a.id, "again");
    await svc.submitReview(b.id, "remembered");
    const s = await svc.getDashboardStats();
    expect(s.reviewed_this_week).toBe(2);
    expect(s.weekly_activity[6]?.count).toBe(4);
  });
});
