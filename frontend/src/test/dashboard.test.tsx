// Issue #10: the dashboard shows the calendar week, Monday to Sunday, with the days after
// today as upcoming slots, and an error when the backend can't be reached.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import type { ComponentType } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { HttpError, services, type DashboardStats } from "@/services";
import { Route as DashboardRoute } from "@/routes/index";

vi.mock("@tanstack/react-router", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@tanstack/react-router")>();
  return {
    ...actual,
    Link: ({ children }: { children: React.ReactNode }) => <span>{children}</span>,
  };
});

const Dashboard = DashboardRoute.options.component as ComponentType;

// Monday 9 November 2026 to Sunday 15 November 2026, as the backend returns it.
const STATS: DashboardStats = {
  total_entries: 3,
  reviewed_this_week: 2,
  weekly_activity: [
    { date: "2026-11-09", count: 2 },
    { date: "2026-11-10", count: 0 },
    { date: "2026-11-11", count: 1 },
    { date: "2026-11-12", count: 0 },
    { date: "2026-11-13", count: 0 },
    { date: "2026-11-14", count: 0 },
    { date: "2026-11-15", count: 0 },
  ],
};

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

const mount = () =>
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <Dashboard />
    </QueryClientProvider>,
  );

async function showWeekOn(today: Date) {
  vi.setSystemTime(today);
  vi.spyOn(services, "getDashboardStats").mockResolvedValue(structuredClone(STATS));
  mount();
  const chart = await screen.findByRole("img", {
    name: "Review activity this week (every review counts)",
  });
  return within(chart).getAllByTestId("chart-day");
}

const labels = (days: HTMLElement[]) => days.map((d) => d.lastElementChild?.textContent);
const upcoming = (days: HTMLElement[]) => days.map((d) => d.hasAttribute("data-upcoming"));
const hasBar = (day: HTMLElement) => within(day).queryByTestId("chart-bar") !== null;

describe("dashboard week", () => {
  it("on a Wednesday shows Monday to Wednesday and Thursday to Sunday as upcoming", async () => {
    const days = await showWeekOn(new Date(2026, 10, 11, 9, 30));
    expect(labels(days)).toEqual(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]);
    expect(upcoming(days)).toEqual([false, false, false, true, true, true, true]);
    // Days up to today: a bar with its count, or the grey stub for 0.
    expect(days.slice(0, 3).map(hasBar)).toEqual([true, true, true]);
    expect(days[0]).toHaveTextContent("2");
    expect(days[2]).toHaveTextContent("1");
    // Upcoming days: only the weekday label, in a lighter tone.
    for (const day of days.slice(3)) {
      expect(hasBar(day)).toBe(false);
      expect(day.firstElementChild).toHaveTextContent(/^$/);
      expect(day.lastElementChild).toHaveClass("text-muted-foreground/90");
    }
    expect(days[2]?.lastElementChild).not.toHaveClass("text-muted-foreground/90");
  });

  it("on a Monday shows Tuesday to Sunday as upcoming", async () => {
    const days = await showWeekOn(new Date(2026, 10, 9, 0, 5));
    expect(upcoming(days)).toEqual([false, true, true, true, true, true, true]);
    expect(hasBar(days[0]!)).toBe(true);
  });

  it("on a Sunday shows no day as upcoming", async () => {
    const days = await showWeekOn(new Date(2026, 10, 15, 23, 59));
    expect(upcoming(days)).toEqual([false, false, false, false, false, false, false]);
    expect(days.every(hasBar)).toBe(true);
  });

  it("shows the totals next to the chart", async () => {
    await showWeekOn(new Date(2026, 10, 11, 12));
    expect(screen.getByText("Words & phrases collected").nextElementSibling).toHaveTextContent("3");
    expect(screen.getByText("Words reviewed this week").nextElementSibling).toHaveTextContent("2");
  });
});

describe("dashboard wording", () => {
  it("labels the tile as words and the chart as reviews", async () => {
    await showWeekOn(new Date(2026, 10, 11, 12));
    expect(screen.getByText("Words reviewed this week")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Reviews per day" })).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: "Review activity this week (every review counts)" }),
    ).toBeInTheDocument();
  });

  it("counts a word reviewed three times once in the tile and three times in the chart", async () => {
    vi.setSystemTime(new Date(2026, 10, 11, 12));
    vi.spyOn(services, "getDashboardStats").mockResolvedValue({
      total_entries: 1,
      reviewed_this_week: 1,
      weekly_activity: STATS.weekly_activity.map((d) =>
        d.date === "2026-11-11" ? { ...d, count: 3 } : { ...d, count: 0 },
      ),
    });
    mount();
    const chart = await screen.findByRole("img", {
      name: "Review activity this week (every review counts)",
    });
    expect(screen.getByText("Words reviewed this week").nextElementSibling).toHaveTextContent("1");
    expect(within(chart).getAllByTestId("chart-day")[2]).toHaveTextContent("3");
  });
});

describe("dashboard errors", () => {
  it("shows its error when the backend can't be reached", async () => {
    vi.spyOn(services, "getDashboardStats").mockRejectedValue(
      new HttpError("GET /dashboard failed: Failed to fetch", null),
    );
    mount();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Couldn't load your progress. Please try again.",
    );
  });
});
