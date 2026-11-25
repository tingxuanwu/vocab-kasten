import { createFileRoute, Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { queryKeys, services } from "@/services";
import { btn, ErrorNote, Loading } from "@/components/AppShell";

export const Route = createFileRoute("/")({
  ssr: false,
  head: () => ({
    meta: [
      { title: "Dashboard — VocabKasten" },
      {
        name: "description",
        content: "Your German vocabulary collection and weekly review activity.",
      },
      { property: "og:title", content: "Dashboard — VocabKasten" },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      {
        property: "og:description",
        content: "Your German vocabulary collection and weekly review activity.",
      },
    ],
  }),
  component: Dashboard,
});

function Dashboard() {
  const { data, isLoading, error } = useQuery({
    queryKey: queryKeys.stats,
    queryFn: () => services.getDashboardStats(),
  });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorNote message="Couldn't load your progress. Please try again." />;
  const max = Math.max(1, ...data.weekly_activity.map((d) => d.count));
  const today = localDay(new Date());

  return (
    <div className="space-y-10">
      <section>
        <h1 className="font-display text-4xl font-semibold tracking-tight md:text-5xl">
          Every word you collect is progress.
        </h1>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link to="/vocabulary" className={btn.primary}>
            Add a word
          </Link>
          <Link to="/review" className={btn.outline}>
            Start review
          </Link>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2">
        <Stat label="Words & phrases collected" value={data.total_entries} />
        <Stat label="Words reviewed this week" value={data.reviewed_this_week} />
      </section>

      <section className="index-card p-6">
        <h2 className="font-display text-xl font-semibold">Reviews per day</h2>
        <div
          className="mt-6 flex h-40 items-end gap-3"
          role="img"
          aria-label="Review activity this week (every review counts)"
        >
          {data.weekly_activity.map((d) => {
            // Days after today haven't happened yet: no count, no bar, a faded label.
            const upcoming = d.date > today;
            return (
              <div
                key={d.date}
                className="flex flex-1 flex-col items-center gap-2"
                data-testid="chart-day"
                data-upcoming={upcoming || undefined}
              >
                <span className="text-xs text-muted-foreground">
                  {upcoming ? "" : d.count || ""}
                </span>
                {!upcoming && (
                  <div
                    data-testid="chart-bar"
                    className={
                      d.count ? "w-full rounded-t bg-primary" : "w-full rounded-t bg-muted"
                    }
                    style={{ height: `${Math.max(6, (d.count / max) * 100)}px` }}
                  />
                )}
                <span
                  className={`text-xs font-medium ${upcoming ? "text-muted-foreground/90" : "text-muted-foreground"}`}
                >
                  {new Date(d.date + "T12:00").toLocaleDateString("en", { weekday: "short" })}
                </span>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}

/** The browser's local date as YYYY-MM-DD, the zone the dashboard request sends. */
function localDay(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="index-card p-6">
      <p className="text-sm text-muted-foreground">{label}</p>
      <p className="mt-1 font-display text-5xl font-semibold text-primary">{value}</p>
    </div>
  );
}
