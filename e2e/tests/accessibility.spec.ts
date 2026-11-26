// Issue #43 (T14): an axe scan of the four pages with seeded data (_docs/testing-standards.md
// §10). In its own file, so an accessibility finding doesn't hide a journey failure.
// Fails on `serious` and `critical` violations and prints them.
import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { expect, test } from "../support/fixtures";
import { moveClockForwardHours } from "../support/clock";

// Rules excluded until their follow-up is fixed. Each entry needs a comment with the reason.
const EXCLUDED_RULES: string[] = [];

async function expectNoSeriousViolations(page: Page, pageName: string): Promise<void> {
  const results = await new AxeBuilder({ page }).disableRules(EXCLUDED_RULES).analyze();
  const serious = results.violations.filter(
    (v) => v.impact === "serious" || v.impact === "critical",
  );
  const report = serious.map((v) => ({
    rule: v.id,
    impact: v.impact,
    help: v.help,
    helpUrl: v.helpUrl,
    targets: v.nodes.map((n) => n.target.join(" ")),
  }));
  if (report.length) console.log(`${pageName}: ${JSON.stringify(report, null, 2)}`);
  expect.soft(report, `serious or critical accessibility violations on ${pageName}`).toEqual([]);
}

test("Dashboard, Vocabulary, an entry and Review with a revealed card have no serious accessibility violations", async ({
  page,
  api,
}) => {
  const entry = await api.createEntry({ term: "die Geborgenheit", meaning: "a feeling of safety" });
  await api.createEntry({ term: "das Fingerspitzengefühl" });
  await api.submitReview(entry.id, "remembered");

  await test.step("Dashboard", async () => {
    await page.goto("/");
    await expect(page.getByText("Words & phrases collected")).toBeVisible();
    await expectNoSeriousViolations(page, "Dashboard");
  });

  await test.step("Vocabulary", async () => {
    await page.goto("/vocabulary");
    await expect(page.getByText("No meaning yet")).toBeVisible();
    await expectNoSeriousViolations(page, "Vocabulary");
  });

  await test.step("Entry page", async () => {
    await page.goto(`/vocabulary/${entry.id}`);
    await expect(page.getByLabel("Meaning (English)")).toHaveValue("a feeling of safety");
    await expectNoSeriousViolations(page, "Entry page");
  });

  await test.step("Review with a revealed card", async () => {
    // Remembered gave the word 3 days, so move past that for it to be due.
    moveClockForwardHours(4 * 24 + 1);
    await page.goto("/review");
    await page.getByRole("button", { name: "Reveal answer" }).click();
    await expect(page.getByText("a feeling of safety", { exact: true })).toBeVisible();
    await expectNoSeriousViolations(page, "Review with a revealed card");
  });
});
