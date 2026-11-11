// Issue #1: the Review page must show what is due each time it is opened,
// while the cards inside one session stay put. Every test reuses one
// QueryClient across mounts, as the app does when navigating between pages.
import { focusManager, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ComponentType } from "react";
import { toast } from "sonner";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createMockService } from "@/services/mock";
import { services, type VocabService } from "@/services";
import { Route as ReviewRoute } from "@/routes/review";

vi.mock("@tanstack/react-router", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@tanstack/react-router")>();
  return {
    ...actual,
    Link: ({ children }: { children: React.ReactNode }) => <span>{children}</span>,
  };
});

const ReviewPage = ReviewRoute.options.component as ComponentType;
let client: QueryClient;
let svc: VocabService;

beforeEach(() => {
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  // Seed data has three due cards, in this order: die Sehnsucht, gemütlich, unterwegs.
  svc = createMockService({ seed: true });
  vi.spyOn(services, "getReviewQueue").mockImplementation(svc.getReviewQueue);
  vi.spyOn(services, "listEntries").mockImplementation(svc.listEntries);
  vi.spyOn(services, "submitReview").mockImplementation(svc.submitReview);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const mount = () =>
  render(
    <QueryClientProvider client={client}>
      <ReviewPage />
    </QueryClientProvider>,
  );
// Leave the page and come back, with no time passing in between.
const revisit = () => {
  cleanup();
  mount();
};
const answer = async (result: "Again" | "Remembered") => {
  fireEvent.click(await screen.findByRole("button", { name: "Reveal answer" }));
  fireEvent.click(screen.getByRole("button", { name: result }));
};
const term = () => screen.getByTestId("card-term").textContent;

describe("review queue across visits", () => {
  it("shows nothing to review after finishing a session and returning", async () => {
    mount();
    for (let i = 0; i < 3; i++) await answer("Remembered");
    await screen.findByText("Nice work!");
    revisit();
    expect(await screen.findByText("Nothing to review right now")).toBeInTheDocument();
  });

  it("never shows already-answered cards, even briefly, when returning", async () => {
    mount();
    for (let i = 0; i < 3; i++) await answer("Remembered");
    await screen.findByText("Nice work!");
    revisit();
    expect(screen.queryByTestId("card-term")).toBeNull();
    expect(screen.getByRole("status")).toHaveTextContent("Loading…");
    await screen.findByText("Nothing to review right now");
  });

  it("shows only the remaining cards after answering one and returning", async () => {
    mount();
    await answer("Remembered");
    await screen.findByText("Card 2 of 3");
    revisit();
    expect(await screen.findByText("Card 1 of 2")).toBeInTheDocument();
    expect(term()).toBe("gemütlich");
  });

  it("still shows a card that was revealed but not answered", async () => {
    mount();
    fireEvent.click(await screen.findByRole("button", { name: "Reveal answer" }));
    revisit();
    expect(await screen.findByText("Card 1 of 3")).toBeInTheDocument();
    expect(term()).toBe("die Sehnsucht");
  });

  it("drops due words that were deleted or lost their meaning elsewhere", async () => {
    mount();
    await screen.findByText("Card 1 of 3");
    cleanup();
    await svc.deleteEntry("seed-1");
    await svc.updateEntry("seed-2", { term: "gemütlich", meaning: "   " });
    mount();
    expect(await screen.findByText("Card 1 of 1")).toBeInTheDocument();
    expect(term()).toBe("unterwegs");
  });

  it("shows the due queue, not the practice cards, after leaving a practice round", async () => {
    mount();
    for (let i = 0; i < 3; i++) await answer("Remembered");
    fireEvent.click(await screen.findByRole("button", { name: "Review again" }));
    await screen.findByText("Card 1 of 4");
    revisit();
    expect(await screen.findByText("Nothing to review right now")).toBeInTheDocument();
  });
});

describe("review next-day note", () => {
  const note =
    "New words are scheduled for the next day. You can practise them now with Review again.";

  it("explains on the empty screen that new words are due the next day", async () => {
    vi.spyOn(services, "getReviewQueue").mockResolvedValue([]);
    mount();
    expect(await screen.findByText("Nothing to review right now")).toBeInTheDocument();
    expect(screen.getByText(note)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Review again" })).toBeInTheDocument();
    expect(screen.queryByText(/will show up here when they're due/)).toBeNull();
  });

  it("repeats the note on the finished screen after the word count", async () => {
    mount();
    for (let i = 0; i < 3; i++) await answer("Remembered");
    expect(await screen.findByText("Nice work!")).toBeInTheDocument();
    expect(screen.getByText("You reviewed 3 words.")).toBeInTheDocument();
    expect(screen.getByText(note)).toBeInTheDocument();
  });
});

describe("review queue within a session", () => {
  it("keeps the count and order while answering", async () => {
    mount();
    await screen.findByText("Card 1 of 3");
    expect(term()).toBe("die Sehnsucht");
    await answer("Remembered");
    await screen.findByText("Card 2 of 3");
    expect(term()).toBe("gemütlich");
    await answer("Remembered");
    await screen.findByText("Card 3 of 3");
    expect(term()).toBe("unterwegs");
  });

  it("does not reload or reshuffle when the browser tab regains focus", async () => {
    mount();
    await answer("Remembered");
    await screen.findByText("Card 2 of 3");
    act(() => {
      focusManager.setFocused(false);
      focusManager.setFocused(true);
    });
    await new Promise((r) => setTimeout(r, 0));
    expect(screen.getByText("Card 2 of 3")).toBeInTheDocument();
    expect(term()).toBe("gemütlich");
    expect(services.getReviewQueue).toHaveBeenCalledTimes(1);
    act(() => focusManager.setFocused(undefined));
  });

  it("does not bring back a card answered Again in the same session", async () => {
    mount();
    await answer("Again");
    await answer("Remembered");
    await answer("Remembered");
    expect(await screen.findByText("You reviewed 3 words.")).toBeInTheDocument();
  });

  it("keeps the same card on screen when a submission fails", async () => {
    const error = vi.spyOn(toast, "error").mockImplementation(() => "");
    vi.mocked(services.submitReview).mockRejectedValueOnce(new Error("offline"));
    mount();
    await answer("Remembered");
    await waitFor(() =>
      expect(error).toHaveBeenCalledWith("Couldn't record that review. Please try again."),
    );
    expect(screen.getByText("Card 1 of 3")).toBeInTheDocument();
    expect(term()).toBe("die Sehnsucht");
  });
});
