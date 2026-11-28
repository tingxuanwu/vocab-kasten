// Takes the three README screenshots on demo data: Vocabulary, Review and Dashboard.
//
// The dashboard should show reviews spread over a week, but the backend clock can only move
// forward (support/clock.ts). So the demo week is next week: entries are created now, each
// review is submitted with the backend clock set to a day of next week, and the screenshots
// are taken on Friday of that week, with the browser clock set to the same moment (the
// dashboard uses the browser's date to grey out the days after today).
//
// Every reviewed word is reviewed exactly once, so "Words reviewed this week" (distinct
// words) equals the sum of the bars (every review).
import { join } from "node:path";
import type { Locator, Page } from "@playwright/test";
import { expect, test } from "../support/fixtures";
import { resetClock, setClockOffset } from "../support/clock";
import { REPO_ROOT } from "../support/env";

const OUT_DIR = join(REPO_ROOT, "screenshots");
const ZONE = "Europe/Berlin";
const DAY_MS = 24 * 60 * 60 * 1000;

type Demo = {
  term: string;
  meaning?: string;
  explanation?: string;
  example_sentence?: string;
  example_translation?: string;
};

// Reviewed once each, on the given weekday of the demo week (0 = Monday).
const REVIEWED: { day: number; entry: Demo }[] = [
  { day: 0, entry: { term: "die Sehnsucht", meaning: "longing, yearning" } },
  { day: 0, entry: { term: "gemütlich", meaning: "cosy, snug" } },
  { day: 1, entry: { term: "das Fernweh", meaning: "wanderlust" } },
  { day: 2, entry: { term: "die Vorfreude", meaning: "the joy of looking forward to something" } },
  { day: 2, entry: { term: "der Ohrwurm", meaning: "a tune stuck in your head" } },
  { day: 2, entry: { term: "sich verabreden", meaning: "to arrange to meet" } },
  { day: 3, entry: { term: "die Ausrede", meaning: "excuse" } },
  { day: 3, entry: { term: "unterwegs", meaning: "on the way, out and about" } },
  { day: 4, entry: { term: "der Termin", meaning: "appointment" } },
];

// Complete but not reviewed: due on the review screen. The first one is the card shown.
const DUE: Demo[] = [
  {
    term: "der Feierabend",
    meaning: "end of the working day",
    explanation: "The free time after work. Also a greeting: „Schönen Feierabend!“",
    example_sentence: "Heute habe ich um fünf Uhr Feierabend.",
    example_translation: "Today I finish work at five.",
  },
  { term: "die Entwicklung", meaning: "development" },
  { term: "Bescheid sagen", meaning: "to let someone know" },
];

// Saved without a meaning: shown as "No meaning yet". Created last, so they're listed first.
const INCOMPLETE: Demo[] = [{ term: "einpflegen" }, { term: "zügig" }];

const SCREENSHOT_DAY = 4; // Friday of the demo week
const REVIEW_HOUR_UTC = 9;
const SCREENSHOT_HOUR_UTC = 16;

/** Today's date in ZONE as [year, month (1-12), day]. */
function todayInZone(): [number, number, number] {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: ZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
  const [year, month, day] = parts.split("-").map(Number);
  return [year, month, day];
}

/**
 * The instant of `hourUtc` on weekday `day` (0 = Monday) of the week after this one in ZONE.
 * Hours between 9 and 16 UTC fall on the same date in Berlin, with or without summer time.
 */
function demoInstant(day: number, hourUtc: number): Date {
  const [year, month, date] = todayInZone();
  const today = new Date(Date.UTC(year, month - 1, date));
  const weekday = (today.getUTCDay() + 6) % 7; // 0 = Monday
  const nextMonday = today.getTime() + (7 - weekday) * DAY_MS;
  return new Date(nextMonday + day * DAY_MS + hourUtc * 3600 * 1000);
}

/** Sets the backend clock to `instant`, which must be in the future. */
function setBackendTime(instant: Date): void {
  setClockOffset(Math.round((instant.getTime() - Date.now()) / 1000));
}

/**
 * Screenshots the full width, from the top down to `last` plus `margin` CSS pixels: no half
 * cards, no empty space. The margin must be smaller than the gap to whatever comes next.
 */
async function shoot(page: Page, name: string, last: Locator, margin = 40): Promise<void> {
  // Wait for web fonts, so the screenshot never shows the fallback font.
  await page.evaluate(() => document.fonts.ready);
  const box = await last.boundingBox();
  if (!box) throw new Error(`${name}: the last element to include is not visible`);
  const width = page.viewportSize()!.width;
  const height = Math.ceil(box.y + box.height + margin);
  await page.screenshot({
    path: join(OUT_DIR, name),
    animations: "disabled",
    caret: "hide",
    fullPage: true,
    clip: { x: 0, y: 0, width, height },
  });
}

test("README screenshots", async ({ page, api }) => {
  const reviewed = [];
  for (const { day, entry } of REVIEWED) reviewed.push({ day, created: await api.createEntry(entry) });
  for (const entry of DUE) await api.createEntry(entry);
  for (const entry of INCOMPLETE) await api.createEntry(entry);

  // New complete entries are due a day after creation, so all are due by next Monday.
  for (const { day, created } of reviewed) {
    setBackendTime(demoInstant(day, REVIEW_HOUR_UTC));
    await api.submitReview(created.id, "remembered");
  }

  const shotTime = demoInstant(SCREENSHOT_DAY, SCREENSHOT_HOUR_UTC);
  setBackendTime(shotTime);
  await page.clock.setFixedTime(shotTime);

  await page.goto("/vocabulary");
  await expect(page.getByText("No meaning yet").first()).toBeVisible();
  // Down to the third row of cards: the two incomplete words, then four complete ones.
  await shoot(page, "vocabulary.png", page.getByRole("link", { name: /^der Termin/ }), 8);

  await page.goto("/review");
  await expect(page.getByTestId("card-term")).toHaveText(DUE[0].term);
  await page.getByRole("button", { name: "Reveal answer" }).click();
  await page.getByRole("button", { name: "Show example" }).click();
  await expect(page.getByText(DUE[0].example_sentence!)).toBeVisible();
  await shoot(page, "review.png", page.getByRole("button", { name: "Remembered" }));

  await page.goto("/");
  const total = REVIEWED.length + DUE.length + INCOMPLETE.length;
  await expect(page.getByText(String(total), { exact: true })).toBeVisible();
  await expect(page.getByText(String(REVIEWED.length), { exact: true }).first()).toBeVisible();
  await shoot(page, "dashboard.png", page.getByRole("img", { name: /Review activity this week/ }).locator("xpath=.."));

  resetClock();
});
