// Issue #43 (T14), journey 1: capture a word without a meaning, then complete it.
// Checks that the capture is saved, that an incomplete word never reaches Review, and that
// completing it shows the meaning in Vocabulary (_docs/testing-standards.md §4).
import { expect, test } from "../support/fixtures";
import { moveClockForwardHours, resetClock } from "../support/clock";
import { entryCard } from "../support/pages";

const TERM = "die Sehnsucht";
const MEANING = "longing";

test("a captured word without a meaning stays out of review until it is completed", async ({
  page,
}) => {
  await test.step("capture a term without a meaning", async () => {
    await page.goto("/vocabulary");
    await page.getByLabel("Quick capture").fill(TERM);
    await page.getByRole("button", { name: "Save", exact: true }).click();

    const card = entryCard(page, TERM);
    await expect(card).toBeVisible();
    await expect(card.getByText("No meaning yet")).toBeVisible();
  });

  await test.step("a day later, the incomplete word isn't in the review queue", async () => {
    moveClockForwardHours(25);
    await page.goto("/review");
    await expect(page.getByRole("heading", { name: "Nothing to review right now" })).toBeVisible();
  });

  await test.step("add the English meaning on the entry page", async () => {
    resetClock();
    await page.goto("/vocabulary");
    await entryCard(page, TERM).click();
    await page.getByLabel("Meaning (English)").fill(MEANING);
    await page.getByRole("button", { name: "Save changes" }).click();

    await expect(page).toHaveURL(/\/vocabulary$/);
    const card = entryCard(page, TERM);
    await expect(card.getByText(MEANING, { exact: true })).toBeVisible();
    await expect(card.getByText("No meaning yet")).toHaveCount(0);
  });

  await test.step("the completed word isn't due yet: new words are due the next day", async () => {
    await page.goto("/review");
    await expect(page.getByRole("heading", { name: "Nothing to review right now" })).toBeVisible();
  });
});
