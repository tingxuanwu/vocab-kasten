import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ComponentType } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMockService } from "@/services/mock";
import { services } from "@/services";
import { Route as EntryRoute } from "@/routes/vocabulary.$id";
import { Route as ReviewRoute } from "@/routes/review";

const { navigate } = vi.hoisted(() => ({ navigate: vi.fn() }));
vi.mock("@tanstack/react-router", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@tanstack/react-router")>();
  return {
    ...actual,
    useNavigate: () => navigate,
    Link: ({ children }: { children: React.ReactNode }) => <span>{children}</span>,
  };
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  navigate.mockReset();
});

function mount(component: unknown) {
  const Page = component as ComponentType;
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <Page />
    </QueryClientProvider>,
  );
}

describe("vocabulary flows", () => {
  it("returns to the vocabulary list after the edit has been saved", async () => {
    const svc = createMockService();
    const entry = await svc.createEntry({ term: "Haus", meaning: "house" });
    vi.spyOn(EntryRoute, "useParams").mockReturnValue({ id: entry.id });
    vi.spyOn(services, "getEntry").mockImplementation(svc.getEntry);
    vi.spyOn(services, "updateEntry").mockImplementation(svc.updateEntry);
    mount(EntryRoute.options.component);
    fireEvent.change(await screen.findByLabelText("Meaning (English)"), {
      target: { value: "home" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
    await waitFor(() => expect(navigate).toHaveBeenCalledWith({ to: "/vocabulary" }));
    expect((await svc.getEntry(entry.id))?.meaning).toBe("home");
  });

  it("replays complete vocabulary after finishing and when no cards are due", async () => {
    const svc = createMockService({ seed: true });
    vi.spyOn(services, "getReviewQueue").mockImplementation(svc.getReviewQueue);
    vi.spyOn(services, "listEntries").mockImplementation(svc.listEntries);
    vi.spyOn(services, "submitReview").mockImplementation(svc.submitReview);
    mount(ReviewRoute.options.component);
    for (let i = 0; i < 3; i++) {
      fireEvent.click(await screen.findByRole("button", { name: "Reveal answer" }));
      fireEvent.click(screen.getByRole("button", { name: "Remembered" }));
    }
    const replay = await screen.findByRole("button", { name: "Review again" });
    expect(await svc.getReviewQueue()).toHaveLength(0);
    fireEvent.click(replay);
    await screen.findByRole("button", { name: "Reveal answer" });
    expect(screen.getByTestId("card-term").textContent).toBe("die Sehnsucht");
    cleanup();
    mount(ReviewRoute.options.component);
    fireEvent.click(await screen.findByRole("button", { name: "Review again" }));
    fireEvent.click(await screen.findByRole("button", { name: "Reveal answer" }));
    expect(screen.getByText("longing, yearning")).toBeInTheDocument();
    expect((await svc.listEntries()).filter((entry) => entry.meaning)).toHaveLength(4);
  });
});
