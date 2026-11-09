// Issue #10: with the real backend, pages show a visible error instead of hanging or
// crashing when it can't be reached, cope with entries changed in another browser, and
// don't send a capture or a review twice.
import { focusManager, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ComponentType } from "react";
import { toast } from "sonner";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createMockService } from "@/services/mock";
import {
  HttpError,
  services,
  ValidationError,
  type VocabService,
  type VocabularyEntry,
} from "@/services";
import { createHttpService } from "@/services/http";
import { Route as EntryRoute } from "@/routes/vocabulary.$id";
import { Route as ReviewRoute } from "@/routes/review";
import { Route as VocabularyRoute } from "@/routes/vocabulary.index";

const { navigate } = vi.hoisted(() => ({ navigate: vi.fn() }));
vi.mock("@tanstack/react-router", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@tanstack/react-router")>();
  return {
    ...actual,
    useNavigate: () => navigate,
    Link: ({ children }: { children: React.ReactNode }) => <span>{children}</span>,
  };
});

const offline = () => new HttpError("Request failed: Failed to fetch", null);

let client: QueryClient;
let svc: VocabService;
let toastError: ReturnType<typeof vi.spyOn>;
let toastInfo: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  svc = createMockService();
  toastError = vi.spyOn(toast, "error").mockImplementation(() => "");
  toastInfo = vi.spyOn(toast, "info").mockImplementation(() => "");
  vi.spyOn(toast, "success").mockImplementation(() => "");
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  navigate.mockReset();
});

function mount(component: unknown) {
  const Page = component as ComponentType;
  return render(
    <QueryClientProvider client={client}>
      <Page />
    </QueryClientProvider>,
  );
}

/** A promise the test settles by hand, to hold a request in flight. */
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => (resolve = r));
  return { promise, resolve };
}

function useService(...methods: (keyof VocabService)[]) {
  for (const m of methods) vi.spyOn(services, m).mockImplementation(svc[m] as never);
}

describe("vocabulary list with the backend unreachable", () => {
  it("shows its error message", async () => {
    vi.spyOn(services, "listEntries").mockRejectedValue(offline());
    mount(VocabularyRoute.options.component);
    expect(await screen.findByRole("alert")).toHaveTextContent("Couldn't load your vocabulary.");
  });

  it("keeps the captured word in the field when saving fails", async () => {
    useService("listEntries", "createEntry");
    vi.mocked(services.createEntry).mockRejectedValueOnce(offline());
    mount(VocabularyRoute.options.component);
    const capture = screen.getByLabelText("Quick capture");
    fireEvent.change(capture, { target: { value: "die Straße" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() =>
      expect(toastError).toHaveBeenCalledWith("Couldn't save. Please try again."),
    );
    expect(capture).toHaveValue("die Straße");
    expect(await svc.listEntries()).toHaveLength(0);
  });
});

describe("quick capture rejected by the backend (422)", () => {
  it("shows an error and keeps the typed text", async () => {
    useService("listEntries", "createEntry");
    vi.mocked(services.createEntry).mockRejectedValueOnce(
      new ValidationError("String should have at most 100 characters"),
    );
    mount(VocabularyRoute.options.component);
    const capture = screen.getByLabelText("Quick capture");
    fireEvent.change(capture, { target: { value: "Äpfel" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() =>
      expect(toastError).toHaveBeenCalledWith("Couldn't save. Please try again."),
    );
    expect(capture).toHaveValue("Äpfel");
    expect(navigate).not.toHaveBeenCalled();
  });
});

describe("quick capture double submit", () => {
  it("creates one entry when Save is pressed twice quickly", async () => {
    useService("listEntries");
    const pending = deferred<VocabularyEntry>();
    const create = vi.spyOn(services, "createEntry").mockReturnValue(pending.promise);
    mount(VocabularyRoute.options.component);
    fireEvent.change(screen.getByLabelText("Quick capture"), { target: { value: "Feierabend" } });
    const save = screen.getByRole("button", { name: "Save" });
    fireEvent.click(save);
    fireEvent.click(save);
    await waitFor(() => expect(create).toHaveBeenCalledTimes(1));
    await act(async () => pending.resolve(await svc.createEntry({ term: "Feierabend" })));
    expect(await screen.findByLabelText("Quick capture")).toHaveValue("");
    expect(create).toHaveBeenCalledTimes(1);
  });

  it("creates one entry when Enter is pressed twice quickly, and saves again afterwards", async () => {
    useService("listEntries", "createEntry");
    mount(VocabularyRoute.options.component);
    const capture = screen.getByLabelText("Quick capture");
    fireEvent.change(capture, { target: { value: "gemütlich" } });
    fireEvent.submit(capture);
    fireEvent.submit(capture);
    await waitFor(() => expect(capture).toHaveValue(""));
    expect(services.createEntry).toHaveBeenCalledTimes(1);
    fireEvent.change(capture, { target: { value: "unterwegs" } });
    fireEvent.submit(capture);
    await waitFor(() => expect(services.createEntry).toHaveBeenCalledTimes(2));
    expect((await svc.listEntries()).map((e) => e.term).sort()).toEqual(["gemütlich", "unterwegs"]);
  });
});

describe("entry page", () => {
  let entry: VocabularyEntry;

  beforeEach(async () => {
    entry = await svc.createEntry({ term: "Äpfel", meaning: "apples" });
    vi.spyOn(EntryRoute, "useParams").mockReturnValue({ id: entry.id });
  });

  const meaning = () => screen.findByLabelText("Meaning (English)");
  const typeMeaning = async (value: string) =>
    fireEvent.change(await meaning(), { target: { value } });

  it("shows its error message when the backend can't be reached", async () => {
    vi.spyOn(services, "getEntry").mockRejectedValue(offline());
    mount(EntryRoute.options.component);
    expect(await screen.findByRole("alert")).toHaveTextContent("Couldn't load this entry.");
  });

  it.each(["seed-1", "999999"])(
    "shows that an old or unknown ID (%s) doesn't exist when the backend answers 404",
    async (id) => {
      vi.mocked(EntryRoute.useParams).mockReturnValue({ id });
      const http = createHttpService({ baseUrl: "/api" });
      vi.spyOn(services, "getEntry").mockImplementation(http.getEntry);
      const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
        new Response(JSON.stringify({ detail: "Entry not found" }), {
          status: 404,
          headers: { "Content-Type": "application/json" },
        }),
      );
      mount(EntryRoute.options.component);
      expect(await screen.findByText("This entry doesn't exist.")).toBeInTheDocument();
      expect(screen.getByText("Back to vocabulary")).toBeInTheDocument();
      expect(fetchSpy.mock.calls[0]?.[0]).toBe(`/api/entries/${id}`);
    },
  );

  it.each([
    ["the backend is unreachable", offline()],
    [
      "the backend rejects it (422)",
      new ValidationError("String should have at most 250 characters"),
    ],
  ])(
    "keeps the typed text and stays on the page when saving fails because %s",
    async (_c, error) => {
      useService("getEntry", "updateEntry");
      vi.mocked(services.updateEntry).mockRejectedValueOnce(error);
      mount(EntryRoute.options.component);
      await typeMeaning("apples, the fruit");
      fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
      await waitFor(() =>
        expect(toastError).toHaveBeenCalledWith("Couldn't save. Please try again."),
      );
      expect(await meaning()).toHaveValue("apples, the fruit");
      expect(navigate).not.toHaveBeenCalled();
    },
  );

  it("says the entry no longer exists when saving an entry deleted elsewhere", async () => {
    useService("getEntry", "updateEntry");
    mount(EntryRoute.options.component);
    await typeMeaning("die Äpfel, plural");
    await svc.deleteEntry(entry.id); // in another browser
    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
    await waitFor(() => expect(toastError).toHaveBeenCalledWith("This entry no longer exists."));
    expect(await meaning()).toHaveValue("die Äpfel, plural");
    expect(navigate).not.toHaveBeenCalled();
  });

  it("treats deleting an entry deleted elsewhere as done and returns to the list", async () => {
    useService("getEntry", "deleteEntry");
    mount(EntryRoute.options.component);
    fireEvent.click(await screen.findByRole("button", { name: "Delete" }));
    await svc.deleteEntry(entry.id); // in another browser
    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    await waitFor(() => expect(navigate).toHaveBeenCalledWith({ to: "/vocabulary" }));
    expect(toastInfo).toHaveBeenCalledWith("This entry was already deleted.");
    expect(toastError).not.toHaveBeenCalled();
  });

  it("stays on the page when deleting fails because the backend is unreachable", async () => {
    useService("getEntry", "deleteEntry");
    vi.mocked(services.deleteEntry).mockRejectedValueOnce(offline());
    mount(EntryRoute.options.component);
    fireEvent.click(await screen.findByRole("button", { name: "Delete" }));
    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    await waitFor(() =>
      expect(toastError).toHaveBeenCalledWith("Couldn't delete. Please try again."),
    );
    expect(navigate).not.toHaveBeenCalled();
    expect(await svc.getEntry(entry.id)).not.toBeNull();
  });

  it("doesn't overwrite what the learner typed when the entry is refetched, and saves it", async () => {
    useService("getEntry", "updateEntry");
    mount(EntryRoute.options.component);
    await typeMeaning("apples, the fruit");
    // Another browser changes the entry, then this window regains focus.
    await svc.updateEntry(entry.id, { term: "der Apfel", meaning: "apple" });
    act(() => {
      focusManager.setFocused(false);
      focusManager.setFocused(true);
    });
    await waitFor(() => expect(services.getEntry).toHaveBeenCalledTimes(2));
    await act(() => client.refetchQueries());
    expect(await meaning()).toHaveValue("apples, the fruit");
    expect(screen.getByLabelText("German word or phrase *")).toHaveValue("Äpfel");
    act(() => focusManager.setFocused(undefined));

    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
    await waitFor(() => expect(navigate).toHaveBeenCalledWith({ to: "/vocabulary" }));
    expect(await svc.getEntry(entry.id)).toMatchObject({
      term: "Äpfel",
      meaning: "apples, the fruit",
    });
  });

  it("keeps the form when a background refetch fails or finds the entry gone", async () => {
    useService("getEntry");
    mount(EntryRoute.options.component);
    await typeMeaning("Obst");
    vi.mocked(services.getEntry).mockRejectedValueOnce(offline());
    await act(() => client.refetchQueries());
    expect(await meaning()).toHaveValue("Obst");
    await svc.deleteEntry(entry.id);
    await act(() => client.refetchQueries());
    expect(await meaning()).toHaveValue("Obst");
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("review with the backend unreachable or entries changed elsewhere", () => {
  beforeEach(() => {
    // Seed data has three due cards, in this order: die Sehnsucht (seed-1), gemütlich
    // (seed-2), unterwegs (seed-5).
    svc = createMockService({ seed: true });
    useService("getReviewQueue", "listEntries", "submitReview");
  });

  const answer = async (result: "Again" | "Remembered") => {
    fireEvent.click(await screen.findByRole("button", { name: "Reveal answer" }));
    fireEvent.click(screen.getByRole("button", { name: result }));
  };
  const term = () => screen.getByTestId("card-term").textContent;
  const skipped = "This word was changed elsewhere, so it was skipped.";

  it("shows its error message when the queue can't be loaded", async () => {
    vi.mocked(services.getReviewQueue).mockRejectedValue(offline());
    mount(ReviewRoute.options.component);
    expect(await screen.findByRole("alert")).toHaveTextContent("Couldn't load your review cards.");
  });

  it("keeps the same card when the backend is unreachable", async () => {
    vi.mocked(services.submitReview).mockRejectedValueOnce(offline());
    mount(ReviewRoute.options.component);
    await answer("Again");
    await waitFor(() =>
      expect(toastError).toHaveBeenCalledWith("Couldn't record that review. Please try again."),
    );
    expect(screen.getByText("Card 1 of 3")).toBeInTheDocument();
    expect(term()).toBe("die Sehnsucht");
  });

  it("skips a card deleted elsewhere and leaves it out of the count", async () => {
    mount(ReviewRoute.options.component);
    await screen.findByText("Card 1 of 3");
    await svc.deleteEntry("seed-1"); // in another browser
    await answer("Remembered");
    await waitFor(() => expect(toastInfo).toHaveBeenCalledWith(skipped));
    expect(await screen.findByText("Card 2 of 3")).toBeInTheDocument();
    expect(term()).toBe("gemütlich");
    await answer("Remembered");
    await answer("Again");
    expect(await screen.findByText("You reviewed 2 words.")).toBeInTheDocument();
    expect(toastError).not.toHaveBeenCalled();
  });

  it("skips a card that lost its meaning elsewhere (409), moving to the end screen", async () => {
    mount(ReviewRoute.options.component);
    await answer("Remembered");
    await answer("Remembered");
    await screen.findByText("Card 3 of 3");
    await svc.updateEntry("seed-5", { term: "unterwegs", meaning: "  " }); // in another browser
    await answer("Again");
    await waitFor(() => expect(toastInfo).toHaveBeenCalledWith(skipped));
    expect(await screen.findByText("You reviewed 2 words.")).toBeInTheDocument();
  });

  it("records one review when an outcome is clicked twice quickly", async () => {
    mount(ReviewRoute.options.component);
    fireEvent.click(await screen.findByRole("button", { name: "Reveal answer" }));
    const again = screen.getByRole("button", { name: "Again" });
    fireEvent.click(again);
    fireEvent.click(again);
    fireEvent.click(screen.getByRole("button", { name: "Remembered" }));
    expect(await screen.findByText("Card 2 of 3")).toBeInTheDocument();
    expect(services.submitReview).toHaveBeenCalledTimes(1);
    expect(await svc.listReviewEvents()).toHaveLength(4); // 3 from the seed, 1 new
  });

  it("disables both outcomes while a review is being recorded", async () => {
    const pending = deferred<VocabularyEntry>();
    vi.mocked(services.submitReview).mockReturnValueOnce(pending.promise);
    mount(ReviewRoute.options.component);
    await answer("Remembered");
    await waitFor(() => expect(screen.getByRole("button", { name: "Remembered" })).toBeDisabled());
    expect(screen.getByRole("button", { name: "Again" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Again" }));
    expect(services.submitReview).toHaveBeenCalledTimes(1);
    await act(async () => pending.resolve(await svc.submitReview("seed-1", "remembered")));
    expect(await screen.findByText("Card 2 of 3")).toBeInTheDocument();
  });
});
