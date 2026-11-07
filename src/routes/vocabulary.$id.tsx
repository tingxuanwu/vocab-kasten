import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { queryKeys, services, type EntryInput } from "@/services";
import { btn, ErrorNote, field, Loading } from "@/components/AppShell";

export const Route = createFileRoute("/vocabulary/$id")({
  ssr: false,
  head: () => ({
    meta: [
      { title: "Edit entry — VocabKasten" },
      { name: "description", content: "View and edit a vocabulary entry." },
      { property: "og:title", content: "Edit entry — VocabKasten" },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      { property: "og:description", content: "View and edit a vocabulary entry." },
    ],
  }),
  component: EntryPage,
});

const fields: { key: keyof EntryInput; label: string; hint?: string; area?: boolean }[] = [
  { key: "term", label: "German word or phrase" },
  { key: "meaning", label: "Meaning (English)", hint: "Adding a meaning makes this word available for review." },
  { key: "explanation", label: "Explanation", area: true },
  { key: "example_sentence", label: "Example sentence (German)", area: true },
  { key: "example_translation", label: "Example translation (English)", area: true },
];

function EntryPage() {
  const { id } = Route.useParams();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const q = useQuery({ queryKey: queryKeys.entry(id), queryFn: () => services.getEntry(id) });
  const [form, setForm] = useState<EntryInput>({ term: "" });
  const [err, setErr] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);

  useEffect(() => {
    if (q.data) setForm({ ...q.data });
  }, [q.data]);

  const save = useMutation({
    mutationFn: () => services.updateEntry(id, form),
    onSuccess: () => {
      toast.success("Saved");
      qc.invalidateQueries();
      navigate({ to: "/vocabulary" });
    },
    onError: () => toast.error("Couldn't save. Please try again."),
  });
  const del = useMutation({
    mutationFn: () => services.deleteEntry(id),
    onSuccess: () => {
      toast.success("Entry deleted");
      qc.invalidateQueries();
      navigate({ to: "/vocabulary" });
    },
    onError: () => toast.error("Couldn't delete. Please try again."),
  });

  if (q.isLoading) return <Loading />;
  if (q.error) return <ErrorNote message="Couldn't load this entry." />;
  if (!q.data)
    return (
      <div className="text-center">
        <p className="text-muted-foreground">This entry doesn't exist.</p>
        <Link to="/vocabulary" className={`${btn.outline} mt-4`}>Back to vocabulary</Link>
      </div>
    );

  return (
    <div className="space-y-6">
      <Link to="/vocabulary" className="text-sm text-muted-foreground hover:text-foreground">← Vocabulary</Link>
      <form
        className="index-card space-y-5 p-6"
        onSubmit={(e) => {
          e.preventDefault();
          if (!form.term.trim()) return setErr("The German word or phrase can't be empty.");
          setErr(null);
          save.mutate();
        }}
      >
        {fields.map((f) => {
          const Comp = f.area ? "textarea" : "input";
          return (
            <div key={f.key}>
              <label htmlFor={f.key} className="text-sm font-medium">{f.label}{f.key === "term" && " *"}</label>
              {f.hint && <p className="text-xs text-muted-foreground">{f.hint}</p>}
              <Comp
                id={f.key}
                className={`${field} mt-1 ${f.key === "term" ? "font-display text-lg" : ""}`}
                rows={2}
                value={form[f.key] ?? ""}
                onChange={(e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm({ ...form, [f.key]: e.target.value })}
                aria-invalid={f.key === "term" && !!err}
              />
              {f.key === "term" && err && <p className="mt-1 text-sm text-destructive">{err}</p>}
            </div>
          );
        })}
        <div className="flex flex-wrap justify-between gap-3 pt-2">
          <button className={btn.primary} disabled={save.isPending}>{save.isPending ? "Saving…" : "Save changes"}</button>
          {confirming ? (
            <div className="flex items-center gap-2" role="alertdialog" aria-label="Confirm deletion">
              <span className="text-sm">Delete this entry and its review history?</span>
              <button type="button" className={btn.danger} onClick={() => del.mutate()} disabled={del.isPending}>Delete</button>
              <button type="button" className={btn.outline} onClick={() => setConfirming(false)}>Cancel</button>
            </div>
          ) : (
            <button type="button" className={btn.outline} onClick={() => setConfirming(true)}>Delete</button>
          )}
        </div>
      </form>
    </div>
  );
}
