// Issue #43 (T14), journey 4: deleting a word updates Vocabulary and the dashboard.
// The backend tests check the numbers. This checks that the dashboard shows fresh numbers after
// a delete, not cached ones (_docs/testing-standards.md §4). The clock isn't moved, because the
// dashboard's "today" comes from the browser's clock.
import { expect, test } from "../support/fixtures";
import { entryCard, statValue, todaysChartCount } from "../support/pages";

test("deleting a reviewed word removes it from the list and lowers the dashboard numbers", async ({
  page,
  api,
}) => {
  const deleted = await api.createEntry({ term: "die Weltanschauung", meaning: "world view" });
  const kept = await api.createEntry({ term: "das Heimweh", meaning: "homesickness" });
  await api.submitReview(deleted.id, "remembered");

  await test.step("the dashboard counts both words and today's review", async () => {
    await page.goto("/");
    await expect(statValue(page, "Words & phrases collected")).toHaveText("2");
    await expect(statValue(page, "Words reviewed this week")).toHaveText("1");
    await expect(todaysChartCount(page)).toHaveText("1");
  });

  await test.step("delete the reviewed word after confirming", async () => {
    await page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: "Vocabulary" }).click();
    await entryCard(page, deleted.term).click();
    await page.getByRole("button", { name: "Delete" }).click();
    await page
      .getByRole("alertdialog", { name: "Confirm deletion" })
      .getByRole("button", { name: "Delete" })
      .click();

    await expect(page).toHaveURL(/\/vocabulary$/);
    await expect(entryCard(page, kept.term)).toBeVisible();
    await expect(entryCard(page, deleted.term)).toHaveCount(0);
  });

  await test.step("the dashboard shows the new numbers without a reload", async () => {
    await page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: "Dashboard" }).click();
    await expect(statValue(page, "Words & phrases collected")).toHaveText("1");
    await expect(statValue(page, "Words reviewed this week")).toHaveText("0");
    await expect(todaysChartCount(page)).toHaveText("");
  });
});
