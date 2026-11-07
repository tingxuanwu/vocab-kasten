import { createFileRoute, Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { queryKeys, services } from "@/services";
import { btn, ErrorNote, Loading } from "@/components/AppShell";

export const Route = createFileRoute("/")({
  ssr: false,
  head: () => ({
    meta: [
      { title: "Dashboard — VocabKasten" },
      { name: "description", content: "Your German vocabulary collection and weekly review activity." },
      { property: "og:title", content: "Dashboard — VocabKasten" },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      { property: "og:description", content: "Your German vocabulary collection and weekly review activity." },
    ],
  }),
  component: Dashboard,
});

function Dashboard() {
  const { data, isLoading, error } = useQuery({ queryKey: queryKeys.stats, queryFn: () => services.getDashboardStats() });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorNote message="Couldn't load your progress. Please try again." />;
  const max = Math.max(1, ...data.weekly_activity.map((d) => d.count));

  return (
    <div className="space-y-10">
      <section>
        <h1 className="font-display text-4xl font-semibold tracking-tight md:text-5xl">Every word you collect is progress.</h1>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link to="/vocabulary" className={btn.primary}>Add a word</Link>
          <Link to="/review" className={btn.outline}>Start review</Link>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2">
        <Stat label="Words & phrases collected" value={data.total_entries} />
        <Stat label="Reviewed this week" value={data.reviewed_this_week} />
      </section>

      <section className="index-card p-6">
        <h2 className="font-display text-xl font-semibold">This week</h2>
        <div className="mt-6 flex h-40 items-end gap-3" role="img" aria-label="Review activity over the last seven days">
          {data.weekly_activity.map((d) => (
            <div key={d.date} className="flex flex-1 flex-col items-center gap-2">
              <span className="text-xs text-muted-foreground">{d.count || ""}</span>
              <div
                className={d.count ? "w-full rounded-t bg-primary" : "w-full rounded-t bg-muted"}
                style={{ height: `${Math.max(6, (d.count / max) * 100)}px` }}
              />
              <span className="text-xs font-medium text-muted-foreground">
                {new Date(d.date + "T12:00").toLocaleDateString("en", { weekday: "short" })}
              </span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="index-card p-6">
      <p className="text-sm text-muted-foreground">{label}</p>
      <p className="mt-1 font-display text-5xl font-semibold text-primary">{value}</p>
    </div>
  );
}
