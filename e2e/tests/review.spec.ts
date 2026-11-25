// Issue #43 (T14), journeys 2 and 3: reviewing due cards in the browser saves the answer, and
// Again and Remembered schedule differently (_docs/testing-standards.md §4).
import { expect, test } from "../support/fixtures";
import { backendNow, moveClockForwardHours } from "../support/clock";

const DAY_MS = 24 * 60 * 60 * 1000;
const ONE_MINUTE_MS = 60 * 1000;

test.describe("review a due card", () => {
  test("hides the meaning until revealed, saves Remembered, and offers the word again in practice", async ({
    page,
    api,
  }) => {
    await api.createEntry({ term: "das Fernweh", meaning: "wanderlust" });
    moveClockForwardHours(25);

    await page.goto("/review");
    await expect(page.getByTestId("card-term")).toHaveText("das Fernweh");
    await expect(page.getByText("wanderlust")).toHaveCount(0);

    await page.getByRole("button", { name: "Reveal answer" }).click();
    await expect(page.getByText("wanderlust", { exact: true })).toBeVisible();

    await page.getByRole("button", { name: "Remembered" }).click();
    await expect(page.getByRole("heading", { name: "Nice work!" })).toBeVisible();

    // The card leaves the screen after any answer. Only a reload, which asks the backend for
    // the due queue again, shows that the answer was saved.
    await page.reload();
    await expect(page.getByRole("heading", { name: "Nothing to review right now" })).toBeVisible();

    // The practice round lists every complete word, due or not.
    await page.getByRole("button", { name: "Review again" }).click();
    await expect(page.getByTestId("card-term")).toHaveText("das Fernweh");
  });
});

test.describe("Again and Remembered", () => {
  test("schedule the next review 1 day and 3 days later", async ({ page, api }) => {
    const first = await api.createEntry({ term: "der Feierabend", meaning: "end of the workday" });
    const second = await api.createEntry({ term: "die Gemütlichkeit", meaning: "cosiness" });
    const idByTerm = new Map([
      [first.term, first.id],
      [second.term, second.id],
    ]);
    moveClockForwardHours(25);

    await page.goto("/review");
    const term = page.getByTestId("card-term");

    // The queue order isn't part of the contract, so read which word is on the card.
    await expect(term).toHaveText(/^(der Feierabend|die Gemütlichkeit)$/);
    const againTerm = (await term.textContent())!.trim();
    const rememberedTerm = againTerm === first.term ? second.term : first.term;

    await page.getByRole("button", { name: "Reveal answer" }).click();
    const againAnsweredAt = backendNow();
    await page.getByRole("button", { name: "Again" }).click();

    await expect(term).toHaveText(rememberedTerm);
    await page.getByRole("button", { name: "Reveal answer" }).click();
    const rememberedAnsweredAt = backendNow();
    await page.getByRole("button", { name: "Remembered" }).click();
    await expect(page.getByRole("heading", { name: "Nice work!" })).toBeVisible();

    const again = await api.getEntry(idByTerm.get(againTerm)!);
    const remembered = await api.getEntry(idByTerm.get(rememberedTerm)!);

    expect(again.interval_days).toBe(1);
    expect(remembered.interval_days).toBe(3);
    expectWithinOneMinute(again.next_review_at, againAnsweredAt.getTime() + 1 * DAY_MS);
    expectWithinOneMinute(remembered.next_review_at, rememberedAnsweredAt.getTime() + 3 * DAY_MS);
  });
});

function expectWithinOneMinute(actual: string | null, expectedMs: number): void {
  expect(actual).not.toBeNull();
  const difference = Math.abs(Date.parse(actual!) - expectedMs);
  expect(difference, `${actual} vs. ${new Date(expectedMs).toISOString()}`).toBeLessThanOrEqual(
    ONE_MINUTE_MS,
  );
}
