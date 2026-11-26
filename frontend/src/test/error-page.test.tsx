// Issue #46 (T24): when a page throws while rendering, the root route's errorComponent shows
// "This page didn't load" instead of a blank screen, logs the error, and offers "Try again"
// and "Go home". The app's real root route gets a test-only child route that throws.
import { QueryClient } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Route as rootRoute } from "@/routes/__root";

const failure = new Error("The page broke while rendering");
let pageThrows = true;

function FlakyPage() {
  if (pageThrows) throw failure;
  return <h1>The page works again</h1>;
}

const flakyRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/flaky",
  component: FlakyPage,
});
const routeTree = rootRoute.addChildren([flakyRoute]);

function openFlakyPage() {
  const router = createRouter({
    routeTree,
    history: createMemoryHistory({ initialEntries: ["/flaky"] }),
    context: { queryClient: new QueryClient() },
  });
  render(<RouterProvider router={router} />);
}

let consoleError: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  pageThrows = true;
  // React and the error page both log the error; keep the test output readable.
  consoleError = vi.spyOn(console, "error").mockImplementation(() => {});
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("a page that throws while rendering", () => {
  it("shows the error page with Try again and Go home, and logs the error", async () => {
    openFlakyPage();

    expect(
      await screen.findByRole("heading", { name: "This page didn't load" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go home" })).toHaveAttribute("href", "/");
    expect(consoleError).toHaveBeenCalledWith(failure);
  });

  it("shows the page after Try again once it no longer throws", async () => {
    openFlakyPage();
    await screen.findByRole("heading", { name: "This page didn't load" });

    pageThrows = false;
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    expect(
      await screen.findByRole("heading", { name: "The page works again" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: "This page didn't load" }),
    ).not.toBeInTheDocument();
  });
});
