// Small readers for parts of the page that have no accessible name of their own.
import type { Locator, Page } from "@playwright/test";

/**
 * The number on a dashboard stat card. It's the element right after the label text, with no
 * accessible link between them (the component tests read it the same way).
 */
export function statValue(page: Page, label: string): Locator {
  return page.getByText(label, { exact: true }).locator("xpath=following-sibling::*[1]");
}

/**
 * Today's count in the "Reviews per day" chart: "1" for one review, "" for none. Each day is a
 * `chart-day`, days after today are marked `data-upcoming`, so today is the last day without it.
 * The chart's accessible name doesn't include the counts, so the existing test IDs are used.
 */
export function todaysChartCount(page: Page): Locator {
  return page
    .getByRole("img", { name: "Review activity this week (every review counts)" })
    .getByTestId("chart-day")
    .and(page.locator(":not([data-upcoming])"))
    .last()
    .locator("span")
    .first();
}

/** An entry card in Vocabulary: a link whose accessible name starts with the term. */
export function entryCard(page: Page, term: string): Locator {
  return page.getByRole("link", { name: new RegExp(`^${escapeRegExp(term)}`) });
}

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
