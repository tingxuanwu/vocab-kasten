// Issue #46 (T24): the app renders only in the browser, so a page opened directly by its URL, or
// reloaded, must show that page: its own title and its link marked as current in the Primary
// navigation, not the Dashboard's. An unknown URL shows the app's 404 page.
import type { Page } from "@playwright/test";
import { expect, test } from "../support/fixtures";

const NAV_LINKS = ["Dashboard", "Vocabulary", "Review"] as const;
type NavLink = (typeof NAV_LINKS)[number];

/** The page has this title, and only `current` is marked as the current page in the navigation. */
async function expectCurrentPage(page: Page, title: string, current: NavLink): Promise<void> {
  await expect(page).toHaveTitle(title);
  const nav = page.getByRole("navigation", { name: "Primary" });
  for (const name of NAV_LINKS) {
    const link = nav.getByRole("link", { name, exact: true });
    if (name === current) await expect(link).toHaveAttribute("aria-current", "page");
    else await expect(link).not.toHaveAttribute("aria-current");
  }
}

test.describe("opening a page by its URL", () => {
  test("shows Review with its title and current link, also after a reload", async ({ page }) => {
    await page.goto("/review");
    await expect(page.getByRole("heading", { name: "Nothing to review right now" })).toBeVisible();
    await expectCurrentPage(page, "Review — VocabKasten", "Review");

    await page.reload();
    await expect(page.getByRole("heading", { name: "Nothing to review right now" })).toBeVisible();
    await expectCurrentPage(page, "Review — VocabKasten", "Review");
  });

  test("shows an entry with its title and Vocabulary as the current link, also after a reload", async ({
    page,
    api,
  }) => {
    const entry = await api.createEntry({
      term: "die Gemütlichkeit",
      meaning: "cosiness",
    });

    await page.goto(`/vocabulary/${entry.id}`);
    await expect(page.getByLabel("German word or phrase")).toHaveValue("die Gemütlichkeit");
    await expectCurrentPage(page, "Edit entry — VocabKasten", "Vocabulary");

    await page.reload();
    await expect(page.getByLabel("German word or phrase")).toHaveValue("die Gemütlichkeit");
    await expectCurrentPage(page, "Edit entry — VocabKasten", "Vocabulary");
  });

  test("shows the 404 page for an unknown URL, with a link home", async ({ page }) => {
    await page.goto("/does-not-exist/deeper");
    await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();

    await page.getByRole("link", { name: "Go home" }).click();
    await expect(page).toHaveURL("/");
    await expect(page.getByText("Words & phrases collected")).toBeVisible();
    await expectCurrentPage(page, "Dashboard — VocabKasten", "Dashboard");
  });
});
