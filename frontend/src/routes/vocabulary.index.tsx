import { createFileRoute, Link } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { isComplete, lengthError, queryKeys, services } from "@/services";
import { btn, ErrorNote, field, Loading } from "@/components/AppShell";

export const Route = createFileRoute("/vocabulary/")({
  ssr: false,
  head: () => ({
    meta: [
      { title: "Vocabulary — VocabKasten" },
      { name: "description", content: "Capture, search and manage your German words and phrases." },
      { property: "og:title", content: "Vocabulary — VocabKasten" },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      {
        property: "og:description",
        content: "Capture, search and manage your German words and phrases.",
      },
    ],
  }),
  component: VocabularyPage,
});

function VocabularyPage() {
  const qc = useQueryClient();
  const [term, setTerm] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const list = useQuery({
    queryKey: queryKeys.entries(search),
    queryFn: () => services.listEntries(search),
  });
  // Set synchronously on submit, so a second Save or Enter before the first save settles is
  // ignored even if the button hasn't re-rendered as disabled yet.
  const saving = useRef(false);

  const create = useMutation({
    mutationFn: (value: string) => services.createEntry({ term: value }),
    onSuccess: (e) => {
      setTerm("");
      toast.success(`Saved “${e.term}”`);
      qc.invalidateQueries();
    },
    // The typed text stays in the field, whatever the reason (offline, or a 422).
    onError: () => toast.error("Couldn't save. Please try again."),
    onSettled: () => {
      saving.current = false;
    },
  });

  return (
    <div className="space-y-8">
      <h1 className="font-display text-4xl font-semibold tracking-tight">Vocabulary</h1>

      <form
        className="index-card p-5"
        onSubmit={(e) => {
          e.preventDefault();
          if (saving.current) return;
          if (!term.trim()) return setErr("Please enter a German word or phrase.");
          const tooLong = lengthError("term", term);
          if (tooLong) return setErr(tooLong);
          setErr(null);
          saving.current = true;
          create.mutate(term);
        }}
      >
        <label htmlFor="capture" className="text-sm font-medium">
          Quick capture
        </label>
        <p className="text-xs text-muted-foreground">
          Save it now — you can add the English meaning later.
        </p>
        <div className="mt-3 flex gap-2">
          <input
            id="capture"
            className={field}
            value={term}
            onChange={(e) => setTerm(e.target.value)}
            placeholder="z. B. die Sehnsucht"
            aria-invalid={!!err}
            aria-describedby={err ? "capture-err" : undefined}
          />
          <button className={btn.primary} disabled={create.isPending}>
            {create.isPending ? "Saving…" : "Save"}
          </button>
        </div>
        {err && (
          <p id="capture-err" className="mt-2 text-sm text-destructive">
            {err}
          </p>
        )}
      </form>

      <div>
        <label htmlFor="search" className="sr-only">
          Search vocabulary
        </label>
        <input
          id="search"
          type="search"
          className={field}
          placeholder="Search by German term or meaning…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      {list.isLoading ? (
        <Loading />
      ) : list.error ? (
        <ErrorNote message="Couldn't load your vocabulary." />
      ) : list.data!.length === 0 ? (
        <p className="py-10 text-center text-muted-foreground">
          {search ? "No matches." : "Your collection is empty. Capture your first word above."}
        </p>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2">
          {list.data!.map((e) => (
            <li key={e.id}>
              <Link
                to="/vocabulary/$id"
                params={{ id: e.id }}
                className="index-card block p-4 transition-transform hover:-translate-y-0.5 focus-visible:outline-2 focus-visible:outline-ring"
              >
                <p className="font-display text-lg font-semibold">{e.term}</p>
                {isComplete(e) ? (
                  <p className="text-sm text-muted-foreground">{e.meaning}</p>
                ) : (
                  <span className="mt-1 inline-block rounded-full bg-accent/40 px-2 py-0.5 text-xs font-medium">
                    No meaning yet
                  </span>
                )}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
