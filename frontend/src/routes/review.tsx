import { createFileRoute, Link } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { toast } from "sonner";
import {
  isComplete,
  NotFoundError,
  queryKeys,
  services,
  ValidationError,
  type ReviewResult,
} from "@/services";
import { btn, ErrorNote, Loading } from "@/components/AppShell";

export const Route = createFileRoute("/review")({
  ssr: false,
  head: () => ({
    meta: [
      { title: "Review — VocabKasten" },
      { name: "description", content: "Flashcard review of your German vocabulary." },
      { property: "og:title", content: "Review — VocabKasten" },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      { property: "og:description", content: "Flashcard review of your German vocabulary." },
    ],
  }),
  component: ReviewPage,
});

// Each visit to the page is one review session with its own queue snapshot.
let sessionCount = 0;

function ReviewPage() {
  const qc = useQueryClient();
  // Snapshot the queue once per session so cards don't reshuffle as they're answered:
  // staleTime: Infinity stops refetches (e.g. on window focus) mid-session. Keying the
  // query by session and dropping it on leave (gcTime: 0) makes every visit load the
  // current queue, and never briefly show an earlier session's cards.
  const [session] = useState(() => ++sessionCount);
  const q = useQuery({
    queryKey: [...queryKeys.queue, session],
    queryFn: () => services.getReviewQueue(),
    staleTime: Infinity,
    gcTime: 0,
  });
  const [index, setIndex] = useState(0);
  const [revealed, setRevealed] = useState(false);
  const [showExample, setShowExample] = useState(false);
  const [done, setDone] = useState(0);
  const [practiceCards, setPracticeCards] = useState<typeof q.data>(undefined);

  const restart = useMutation({
    mutationFn: async () => (await services.listEntries()).filter(isComplete),
    onSuccess: (cards) => {
      setPracticeCards(cards);
      setIndex(0);
      setDone(0);
      setRevealed(false);
      setShowExample(false);
      if (!cards.length) toast.info("Add a meaning to a word before reviewing it.");
    },
    onError: () => toast.error("Couldn't load your review cards. Please try again."),
  });

  // Set synchronously on click: the outcome buttons are disabled while a review is pending,
  // but only from the next render, so a fast second click would otherwise record twice.
  const answering = useRef(false);
  const submit = useMutation({
    mutationFn: ({ id, result }: { id: string; result: ReviewResult }) =>
      services.submitReview(id, result),
    onSuccess: () => {
      setDone((d) => d + 1);
      nextCard();
    },
    onSettled: () => {
      answering.current = false;
    },
    onError: (error) => {
      // Deleted (404) or lost its meaning (409) in another browser: asking again can't
      // succeed, so skip the card instead of leaving the session stuck on it.
      if (error instanceof NotFoundError || error instanceof ValidationError) {
        toast.info("This word was changed elsewhere, so it was skipped.");
        nextCard();
        return;
      }
      toast.error("Couldn't record that review. Please try again.");
    },
  });

  function nextCard() {
    setIndex((i) => i + 1);
    setRevealed(false);
    setShowExample(false);
    qc.invalidateQueries({ queryKey: queryKeys.stats });
    qc.invalidateQueries({ queryKey: queryKeys.all });
  }

  const answer = (id: string, result: ReviewResult) => {
    if (answering.current) return;
    answering.current = true;
    submit.mutate({ id, result });
  };

  if (q.isLoading) return <Loading />;
  if (q.error) return <ErrorNote message="Couldn't load your review cards." />;
  const cards = practiceCards ?? q.data ?? [];
  const card = cards[index];

  if (!card)
    return (
      <div className="index-card mx-auto max-w-lg p-10 text-center">
        <h1 className="font-display text-3xl font-semibold">
          {done ? "Nice work!" : "Nothing to review right now"}
        </h1>
        {done > 0 && (
          <p className="mt-2 text-muted-foreground">
            {`You reviewed ${done} ${done === 1 ? "word" : "words"}.`}
          </p>
        )}
        <p className="mt-2 text-muted-foreground">
          New words are scheduled for the next day. You can practise them now with Review again.
        </p>
        <div className="mt-6 flex justify-center gap-3">
          <Link to="/vocabulary" className={btn.outline}>
            Go to vocabulary
          </Link>
          <button
            className={btn.primary}
            disabled={restart.isPending}
            onClick={() => restart.mutate()}
          >
            {restart.isPending ? "Loading…" : "Review again"}
          </button>
        </div>
      </div>
    );

  return (
    <div className="mx-auto max-w-lg space-y-4">
      <p className="text-sm text-muted-foreground">
        Card {index + 1} of {cards.length}
      </p>
      <div className="index-card index-card-ruled flex min-h-72 flex-col items-center justify-center p-8 text-center">
        <p className="font-display text-4xl font-semibold" data-testid="card-term">
          {card.term}
        </p>
        {revealed && (
          <div className="mt-6 space-y-3">
            <p className="text-xl">{card.meaning}</p>
            {card.explanation && (
              <p className="text-sm text-muted-foreground">{card.explanation}</p>
            )}
            {card.example_sentence &&
              (showExample ? (
                <div className="text-sm">
                  <p className="italic">{card.example_sentence}</p>
                  {card.example_translation && (
                    <p className="text-muted-foreground">{card.example_translation}</p>
                  )}
                </div>
              ) : (
                <button
                  className="text-sm font-medium text-primary underline underline-offset-4"
                  onClick={() => setShowExample(true)}
                >
                  Show example
                </button>
              ))}
          </div>
        )}
      </div>
      {revealed ? (
        <div className="grid grid-cols-2 gap-3">
          <button
            className={btn.outline}
            disabled={submit.isPending}
            onClick={() => answer(card.id, "again")}
          >
            Again
          </button>
          <button
            className={btn.success}
            disabled={submit.isPending}
            onClick={() => answer(card.id, "remembered")}
          >
            Remembered
          </button>
        </div>
      ) : (
        <button className={`${btn.primary} w-full`} onClick={() => setRevealed(true)} autoFocus>
          Reveal answer
        </button>
      )}
    </div>
  );
}
