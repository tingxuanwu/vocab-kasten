// Issue #10: the quick-capture field and the edit form enforce the backend's length limits
// with a visible inline error before submit, never by cutting off the learner's text.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ComponentType } from "react";
import { toast } from "sonner";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createMockService } from "@/services/mock";
import { MAX_LENGTHS, services, type VocabService, type VocabularyEntry } from "@/services";
import { Route as EntryRoute } from "@/routes/vocabulary.$id";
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

let svc: VocabService;

beforeEach(() => {
  svc = createMockService();
  vi.spyOn(toast, "success").mockImplementation(() => "");
  vi.spyOn(toast, "error").mockImplementation(() => "");
  for (const m of ["listEntries", "createEntry", "getEntry", "updateEntry"] as const)
    vi.spyOn(services, m).mockImplementation(svc[m] as never);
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

/** German-looking text of exactly n code points. */
const text = (n: number) => "Straße ".repeat(Math.ceil(n / 7)).slice(0, n);

it("uses the limits from openapi.yaml's EntryInput", () => {
  expect(MAX_LENGTHS).toEqual({
    term: 100,
    meaning: 250,
    explanation: 1000,
    example_sentence: 250,
    example_translation: 250,
  });
});

describe("quick capture length limit", () => {
  const capture = () => screen.getByLabelText("Quick capture");
  const submit = (value: string) => {
    fireEvent.change(capture(), { target: { value } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
  };

  it("keeps a pasted 101-character word whole and shows the limit instead of saving", async () => {
    mount(VocabularyRoute.options.component);
    const long = text(101);
    submit(long);
    expect(await screen.findByText("Keep this under 100 characters.")).toHaveClass(
      "text-destructive",
    );
    expect(capture()).toHaveValue(long);
    expect(capture()).not.toHaveAttribute("maxlength");
    expect(capture()).toHaveAttribute("aria-invalid", "true");
    expect(capture()).toHaveAttribute("aria-describedby", "capture-err");
    expect(services.createEntry).not.toHaveBeenCalled();
  });

  it("saves a word of exactly 100 characters", async () => {
    mount(VocabularyRoute.options.component);
    submit(text(100));
    await waitFor(() => expect(services.createEntry).toHaveBeenCalledWith({ term: text(100) }));
    expect(screen.queryByText(/Keep this under/)).toBeNull();
  });

  it("counts characters, not UTF-16 units: 100 emoji are accepted", async () => {
    mount(VocabularyRoute.options.component);
    const emoji = "😀".repeat(100);
    expect(emoji.length).toBe(200);
    submit(emoji);
    await waitFor(() => expect(services.createEntry).toHaveBeenCalledWith({ term: emoji }));
  });

  it("counts the raw text before trimming: a space and 100 letters is too long", async () => {
    mount(VocabularyRoute.options.component);
    submit(" " + "ä".repeat(100));
    expect(await screen.findByText("Keep this under 100 characters.")).toBeInTheDocument();
    expect(services.createEntry).not.toHaveBeenCalled();
  });

  it("clears the error on the next submit once the word is short enough", async () => {
    mount(VocabularyRoute.options.component);
    submit(text(101));
    await screen.findByText("Keep this under 100 characters.");
    submit(text(100));
    await waitFor(() => expect(services.createEntry).toHaveBeenCalledTimes(1));
    expect(screen.queryByText("Keep this under 100 characters.")).toBeNull();
  });
});

describe("edit form length limits", () => {
  let entry: VocabularyEntry;

  beforeEach(async () => {
    entry = await svc.createEntry({ term: "die Straße", meaning: "the street" });
    vi.spyOn(EntryRoute, "useParams").mockReturnValue({ id: entry.id });
  });

  const labels = {
    term: "German word or phrase *",
    meaning: "Meaning (English)",
    explanation: "Explanation",
    example_sentence: "Example sentence (German)",
    example_translation: "Example translation (English)",
  } as const;
  const set = async (field: keyof typeof labels, value: string) =>
    fireEvent.change(await screen.findByLabelText(labels[field]), { target: { value } });
  const save = () => fireEvent.click(screen.getByRole("button", { name: "Save changes" }));

  it("shows an error under each field that is over its limit and keeps all the text", async () => {
    mount(EntryRoute.options.component);
    await set("term", text(101));
    await set("meaning", text(251));
    await set("explanation", text(1001));
    await set("example_sentence", text(251));
    await set("example_translation", text(251));
    save();
    expect(await screen.findByText("Keep this under 100 characters.")).toBeInTheDocument();
    expect(screen.getAllByText("Keep this under 250 characters.")).toHaveLength(3);
    expect(screen.getByText("Keep this under 1000 characters.")).toBeInTheDocument();
    for (const [field, label] of Object.entries(labels)) {
      const input = screen.getByLabelText(label);
      expect(input).toHaveAttribute("aria-invalid", "true");
      expect(input).toHaveAttribute("aria-describedby", `${field}-err`);
      expect(input).not.toHaveAttribute("maxlength");
    }
    expect(screen.getByLabelText(labels.explanation)).toHaveValue(text(1001));
    expect(services.updateEntry).not.toHaveBeenCalled();
    expect(navigate).not.toHaveBeenCalled();
  });

  it("shows only the error of the one field over its limit", async () => {
    mount(EntryRoute.options.component);
    await set("meaning", text(251));
    save();
    expect(await screen.findByText("Keep this under 250 characters.")).toBeInTheDocument();
    expect(screen.getByLabelText(labels.term)).toHaveAttribute("aria-invalid", "false");
    expect(services.updateEntry).not.toHaveBeenCalled();
  });

  it("saves every field at exactly its limit", async () => {
    mount(EntryRoute.options.component);
    await set("term", text(100));
    await set("meaning", text(250));
    await set("explanation", text(1000));
    await set("example_sentence", "😀".repeat(250));
    await set("example_translation", text(250));
    save();
    await waitFor(() => expect(navigate).toHaveBeenCalledWith({ to: "/vocabulary" }));
    expect(await svc.getEntry(entry.id)).toMatchObject({
      term: text(100),
      explanation: text(1000),
      example_sentence: "😀".repeat(250),
    });
  });

  it("rejects a whitespace-only optional field over its limit", async () => {
    mount(EntryRoute.options.component);
    await set("example_translation", " ".repeat(251));
    save();
    expect(await screen.findByText("Keep this under 250 characters.")).toBeInTheDocument();
    expect(services.updateEntry).not.toHaveBeenCalled();
  });

  it("clears the error on the next submit once the text is shortened to the limit", async () => {
    mount(EntryRoute.options.component);
    await set("meaning", text(251));
    save();
    await screen.findByText("Keep this under 250 characters.");
    await set("meaning", text(250));
    save();
    await waitFor(() => expect(services.updateEntry).toHaveBeenCalledTimes(1));
    expect(screen.queryByText("Keep this under 250 characters.")).toBeNull();
  });
});
