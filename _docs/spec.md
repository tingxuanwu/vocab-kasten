# VocabKasten --- Product & Technical Specification

**Status:** MVP specification\
**Product:** VocabKasten\
**Learning language:** German\
**MVP interface and meaning language:** English\
**Target audience:** Anyone learning German

------------------------------------------------------------------------

## 1. Product overview

VocabKasten is a personal vocabulary collection and review application
for people learning German. It helps learners capture German words and
phrases they encounter, add meanings and optional learning notes, and
review completed entries with a simple spaced-repetition schedule.

The core product principle is frictionless capture: learners should be
able to save an interesting word immediately, even when they do not yet
know its meaning, and complete the entry later.

The MVP is intentionally small, dependable, and suitable for a first
portfolio project. It does not depend on a live AI service. Its
architecture should leave room for future AI-assisted suggestions and
additional localization without implementing those capabilities now.

## 2. Target audience and language

-   **Target audience:** Anyone learning German. The MVP is not
    exclusively positioned for native English speakers or a particular
    proficiency level.
-   **Learning language:** German.
-   **MVP interface language:** English.
-   **MVP meaning language:** English.
-   **Future localization:** Additional interface and meaning languages
    are future possibilities, not MVP requirements.
-   Do not assign CEFR levels to vocabulary entries. Learners choose
    words based on their own needs and interests.

Use language-neutral field names such as `term`, `meaning`, and
`example_sentence` rather than names that hard-code English into the
data model. The MVP interface can explain that meanings are entered in
English.

## 3. Product goals

1.  Let learners quickly capture a German word or phrase.
2.  Allow an entry to be saved before its meaning is known.
3.  Let learners add or edit an English meaning and optional supporting
    information.
4.  Make the vocabulary collection easy to browse, search, edit, and
    delete.
5.  Provide a simple flashcard review flow for entries that have a
    meaning.
6.  Track review activity and show progress in a positive,
    non-judgmental way.
7.  Keep the application straightforward to run, test, understand, and
    extend.

## 4. MVP scope and non-goals

### Included in the MVP

-   Manual capture of German words and phrases by typing or pasting.
-   Incomplete entries that can be completed later.
-   Manually entered English meanings and optional learning details.
-   Vocabulary collection, search, editing, and deletion.
-   Flashcard review with **Again** and **Remembered** outcomes.
-   Deterministic rule-based spaced-repetition scheduling.
-   A simple, encouraging dashboard.
-   SQLite persistence.
-   Backend and end-to-end testing.
-   GitHub Actions continuous integration.

### Added after the MVP

-   A Docker image that runs the whole app: FastAPI serves the API and
    the built frontend from one origin, with SQLite in a volume (owner
    decision 2026-11-26, #48).
-   PostgreSQL as a second supported database, chosen by the database
    URL (#50). SQLite stays the default.
-   Docker Compose: PostgreSQL and the app together, settings from a
    git-ignored `.env` (#52).

### Explicitly excluded from the MVP

-   Live LLM/API-generated meanings, explanations, examples,
    translations, or related words.
-   AI-generated word maps or word-connection suggestions.
-   User accounts, authentication, multi-user support, or cloud
    synchronization.
-   Additional interface or translation localizations.
-   CEFR classification or automatic difficulty estimation.
-   Speech recognition, text-to-speech, pronunciation scoring, or audio
    features.
-   Browser scraping, browser extensions, or automatic page capture.
-   Telegram or other reminders and notifications.
-   Complex or adaptive spaced-repetition algorithms.
-   Graph databases, microservices, message queues, or distributed
    architecture.
-   PostgreSQL, AWS deployment, and production cloud infrastructure for
    this MVP. (Docker and PostgreSQL were added after the MVP; see above.)

These are scope decisions for the MVP, not claims that such capabilities
could never be useful.

## 5. Core user journeys

### 5.1 Capture a word quickly

1.  The learner opens the vocabulary collection or capture interface.
2.  They enter a German word or phrase.
3.  They save it without having to provide a meaning.
4.  The entry appears in the collection as incomplete.
5.  The learner can return later to add its meaning.

### 5.2 Complete a vocabulary entry

1.  The learner opens an incomplete entry.
2.  They enter an English meaning.
3.  They may optionally add an explanation, a German example sentence,
    and an English translation of that sentence.
4.  They save the entry.
5.  Once a meaning exists, the entry becomes eligible for flashcard
    review. Its first review is scheduled for one day later.

### 5.3 Browse and manage vocabulary

The learner can: - View the vocabulary collection, including incomplete
entries. - Search entries by German term and, where practical, by
meaning. - Open an entry to view its details. - Edit the term, meaning,
explanation, example sentence, and example translation. - Delete an
entry.

### 5.4 Review vocabulary

1.  The learner starts a review session.
2.  The app presents the German term or phrase without showing its
    meaning.
3.  The learner chooses to reveal the answer.
4.  The app displays the meaning.
5.  If an example sentence exists, the learner can optionally view it.
6.  The learner chooses **Again** or **Remembered**.
7.  The app records the review result and schedules the next review.

Only entries with a meaning are eligible for review. Incomplete entries
remain in the collection but are excluded from the review queue.

## 6. Functional requirements and business rules

### 6.1 Create and complete entries

-   A vocabulary entry represents a German word or phrase. The learner
    decides what counts as one entry.
-   The term is required and must not be blank.
-   A meaning is optional when creating an entry.
-   Explanation, example sentence, and example translation are optional.
-   The app should preserve the learner's submitted text rather than
    silently rewriting it.
-   An entry without a meaning is **incomplete**.
-   Incomplete entries remain visible and searchable in the collection.
-   Incomplete entries must not appear in the flashcard review queue.
-   Adding a non-blank meaning makes an entry complete and eligible for
    review.
-   When an entry first becomes complete, initialize its first review
    interval to one day and set its due date one day later.

### 6.2 Edit entries

-   The learner can edit all user-entered vocabulary fields.
-   Editing optional explanatory fields does not make an entry
    incomplete if it still has a meaning.
-   If the meaning is removed or becomes blank, the entry becomes
    incomplete and must be excluded from review.
-   Recommended scheduling behavior: when an entry becomes incomplete,
    clear its next-review date; when a meaning is added again,
    initialize it as a new review item with a one-day interval.
-   Keep this behavior consistent and cover it with automated tests.

### 6.3 Delete entries

-   The learner can delete an entry.
-   Deleting an entry also deletes all associated review events through
    database cascade deletion.
-   Review history is not retained after the vocabulary entry is
    deleted.
-   The UI should ask for confirmation before an irreversible deletion.
-   This behavior must be documented in the implementation and tested.

### 6.4 Search

-   The learner can search the collection by German term.
-   Search should be case-insensitive.
-   Search results include both complete and incomplete entries.
-   Searching by meaning is desirable if it fits the MVP without
    disproportionate complexity.

### 6.5 Flashcard review

-   The review front shows only the German term or phrase.
-   The meaning remains hidden until the learner chooses to reveal it.
-   The example sentence and translation are optional supporting
    content; neither is required for review.
-   The learner records one of two outcomes: **Again** or
    **Remembered**.
-   Revealing the answer alone does not count as a completed review.
-   A review is completed only when the learner submits an outcome.
-   Only complete entries with a meaning can enter the review queue.

### 6.6 Spaced-repetition scheduling

Use the following deterministic schedule:

  Review outcome / state                                    Next interval
  ------------------------------------------------------ ----------------
  Newly completed entry                                             1 day
  Again                                                    Reset to 1 day
  First consecutive Remembered after a new/reset state             3 days
  Second consecutive Remembered                                    7 days
  Third consecutive Remembered                                    14 days
  Fourth and subsequent consecutive Remembered                    30 days

Implementation rules:

-   A newly completed entry starts with a one-day interval and becomes
    due one day after its meaning is saved.
-   If the learner selects **Again**, reset the consecutive-remembered
    count and set the next interval to one day.
-   If the learner selects **Remembered**, increase the
    consecutive-remembered count and use the corresponding interval: 3,
    7, 14, then 30 days.
-   Calculate `next_review_at` from the review timestamp plus the
    selected interval.
-   Store each completed review as a review event, including its result
    and the interval applied.
-   Keep scheduling logic in a backend service so it can be tested
    independently.

This is a simple engineering heuristic for the MVP, not a claim that the
intervals are scientifically optimal.

### 6.7 Dashboard and progress

The dashboard should be encouraging and easy to understand.

Show: - Total words/phrases collected. - Words reviewed this week. - A
single weekly activity visualization showing review activity in the
current calendar week, Monday to Sunday. - A short positive message, for example: "Every word
you collect is progress."

Do not show: - A separate study-days metric in addition to the weekly
activity visualization. - A due-today count as a prominent progress
metric. - A successful-recall percentage or accuracy score. - A
new-words-this-week metric in the MVP.

Progress values should be derived from vocabulary entries and review
events rather than maintained as independent counters.

## 7. UX and visual direction

The existing frontend (originally generated with Lovable) is the starting
implementation and visual reference.

-   Preserve the approved visual design when integrating backend
    functionality.
-   Do not independently redesign the interface unless needed for
    usability, accessibility, or consistency.
-   Use an English interface throughout the MVP.
-   Primary navigation should make **Dashboard**, **Vocabulary**, and
    **Review** easy to find.
-   Make incomplete entries visibly distinguishable without presenting
    them as failures.
-   Keep the flashcard answer hidden until explicitly revealed.
-   Make **Again** and **Remembered** clear and unambiguous.
-   Use positive, non-judgmental progress language.
-   Include appropriate loading, empty, success, and error states.
-   Avoid unnecessary animation and interaction complexity.
-   Ensure forms have clear labels, validation, and keyboard-accessible
    controls.

## 8. Domain model and data

The exact implementation may evolve, but it must preserve the following
domain concepts and relationships.

### 8.1 VocabularyEntry

Suggested fields:

  -----------------------------------------------------------------------
  Field                               Type / intent
  ----------------------------------- -----------------------------------
  `id`                                Primary key

  `term`                              Required German word or phrase

  `meaning`                           Nullable English meaning

  `explanation`                       Optional learner-written
                                      explanation

  `example_sentence`                  Optional German example sentence

  `example_translation`               Optional English translation of the
                                      example

  `created_at`                        Creation timestamp

  `updated_at`                        Last update timestamp

  `next_review_at`                    Nullable next scheduled review
                                      timestamp

  `interval_days`                     Current scheduled interval

  `consecutive_remembered`            Consecutive Remembered count used
                                      by the scheduler
  -----------------------------------------------------------------------

The distinction between incomplete and review-eligible entries must
remain explicit and testable.

### 8.2 ReviewEvent

Suggested fields:

  -----------------------------------------------------------------------
  Field                               Type / intent
  ----------------------------------- -----------------------------------
  `id`                                Primary key

  `vocabulary_entry_id`               Foreign key to `VocabularyEntry`

  `reviewed_at`                       Timestamp when the outcome was
                                      submitted

  `result`                            `again` or `remembered`

  `previous_interval_days`            Interval before this review, if
                                      applicable

  `next_interval_days`                Interval selected by this review
  -----------------------------------------------------------------------

Relationship: one `VocabularyEntry` has many `ReviewEvent` records. A
review event must reference an existing vocabulary entry.

Enable SQLite foreign-key enforcement. Configure the relationship so
deleting a vocabulary entry cascades to its review events. Test the
cascade behavior.

### 8.3 Derived states

-   **Incomplete:** `meaning` is null or blank.
-   **Complete / review-eligible:** a non-blank `meaning` exists.
-   **Due for review:** the entry is complete and `next_review_at` is at
    or before the current time.
-   **Not yet due:** the entry is complete and `next_review_at` is in
    the future.

Do not store redundant dashboard totals if they can be derived reliably
from the underlying records.

### 8.4 Timestamps

-   Store timestamps consistently, preferably as UTC.
-   Convert timestamps for display in the user's local timezone.
-   Use a consistent API format, preferably ISO 8601 with timezone
    information.
-   Keep date arithmetic in the backend.

## 9. API and frontend/backend integration

FastAPI should expose a documented REST API and generate an OpenAPI
schema.

The exact endpoint naming can be finalized during implementation, but
the API must support these capabilities:

  -----------------------------------------------------------------------
  Capability                          Expected behavior
  ----------------------------------- -----------------------------------
  Create entry                        Accept a required term and optional
                                      meaning/details

  List entries                        Return complete and incomplete
                                      entries

  Get entry                           Return one entry by ID

  Update entry                        Update editable vocabulary fields

  Delete entry                        Delete the entry and cascade-delete
                                      review events

  Search entries                      Search by term; meaning search if
                                      included

  Get review queue                    Return only complete entries due
                                      for review

  Submit review                       Record Again/Remembered and update
                                      scheduling

  Get dashboard                       Return derived collection and
                                      weekly review statistics
  -----------------------------------------------------------------------

Integration principles:

-   Define request and response schemas with Pydantic.
-   Return appropriate HTTP status codes and clear validation errors.
-   Do not expose database ORM objects directly as an accidental API
    contract.
-   Keep API field names and date formats consistent.
-   Use the generated OpenAPI documentation as the shared
    frontend/backend contract.
-   The frontend should call the backend through a small, centralized
    API/service layer rather than scattering raw HTTP calls throughout
    components.
-   Agree on endpoint paths, payloads, response shapes, and error
    behavior before frontend/backend integration.

## 10. Architecture and technology choices

### Frontend

-   React.
-   TypeScript.
-   Vite, as the existing frontend already uses.
-   The existing styling and component system. Read the code in the area
    being changed before changing it.

### Backend

-   Python.
-   FastAPI.
-   Pydantic for request/response validation and schema definitions.
-   SQLAlchemy for database access and ORM mapping.

### Database

-   SQLite for MVP persistence, and the default.
-   PostgreSQL is supported too (added after the MVP, #50), through the
    `psycopg` driver. The database URL alone chooses the database.
-   Use SQLAlchemy models and a clear database/session configuration.
-   Keep database-specific code limited to what each database needs,
    such as SQLite's foreign-key setting and 64-bit IDs (`BIGINT` in
    PostgreSQL). The backend tests run on both.

### Testing

-   `pytest` for backend unit and API integration tests.
-   Playwright for a small number of end-to-end browser tests covering
    the most important user journeys.
-   Vitest and React Testing Library are optional if time permits.
-   Important behaviors to test include creating an incomplete entry,
    completing it and making it review-eligible, review scheduling, and
    deletion with review-event cascade.

### Packaging

-   One Docker image, built in two stages: Node builds the frontend into
    static files, then a Python image runs the backend with uvicorn and
    serves those files. Page URLs fall back to `index.html`; `/api` paths
    and missing files stay a 404.
-   Settings come from environment variables with defaults in the image.
    The SQLite file lives in a volume mounted at `/data`.
-   The image has a health check that requests an endpoint which reads
    the database.
-   Docker Compose runs the image with PostgreSQL in a second container.
    The app starts once PostgreSQL is healthy. Only the app's port is
    published.

### Continuous integration

-   GitHub Actions should run the automated test suite on pushes and
    pull requests.
-   Use a separate test SQLite database or an isolated temporary
    database for tests.
-   The MVP includes continuous integration (automated checks), not
    automatic deployment. Do not describe it as full CI/CD unless a
    deployment workflow is added later.

### Excluded infrastructure

The MVP does not require AWS or another cloud deployment target,
PostgreSQL, Docker Compose, microservices, message queues, or graph
databases. A Docker image, PostgreSQL support and Docker Compose were
added after the MVP (see Packaging and Database).

## 11. Suggested repository structure

This is a guide, not a mandate. The actual repository's structure and
conventions take precedence; do not reorganize it merely to match this
example.

``` text
vocabkasten/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── hooks/
│   │   ├── types/
│   │   └── App.tsx
│   ├── package.json
│   └── vite.config.ts
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── database.py
│   │   └── main.py
│   ├── tests/
│   └── requirements.txt
├── .github/
│   └── workflows/
│       └── ci.yml
├── .gitignore
└── README.md
```

## 12. Domain workflow and Event Storming

The app's workflow can be described with the following domain events:

1.  **Vocabulary Word Submitted** --- the learner submits a German term
    or phrase.
2.  **Vocabulary Entry Created** --- the app stores the entry; it may be
    incomplete.
3.  **Vocabulary Entry Completed** --- the learner supplies a meaning,
    making the entry review-eligible.
4.  **Vocabulary Entry Updated** --- the learner changes entry details.
5.  **Vocabulary Entry Deleted** --- the learner deletes the entry and
    its review history.
6.  **Review Session Started** --- the learner begins reviewing due
    entries.
7.  **Vocabulary Answer Revealed** --- the learner reveals the answer;
    this is not yet a completed review.
8.  **Review Completed** --- the learner submits Again or Remembered.
9.  **Next Review Scheduled** --- the app calculates and stores the next
    due date.

"Word encountered" happens outside the application. The app's workflow
begins when the learner chooses to capture it.

Potential commands include: submit vocabulary word, complete vocabulary
entry, edit entry, delete entry, start review, reveal answer, and submit
review result.

This is a domain-analysis aid. It does not imply that the application
should use event sourcing or a message-driven architecture.

## 13. Problem Frames

The product can be understood through several problem frames. These are
different ways to analyze the problem and system boundary, not feature
categories.

### Simple Workpieces Frame (SWF)

The vocabulary entry is a workpiece that the learner creates, edits,
completes, and deletes. The learner controls its content.

### Information Display Frame (IDF)

The application displays the vocabulary collection, entry details,
review prompts, and learning progress. Information should be accurate,
understandable, and derived from persisted data.

### Commanded-behavior Frame (CBF)

The learner explicitly commands actions such as saving an entry,
starting a review, revealing an answer, submitting a review result, or
deleting an entry. The system responds to those commands.

### Required-behavior Frame (RBF)

The application enforces required constraints: a term must exist,
incomplete entries cannot enter the review queue, review results update
schedules consistently, and deleted entries must not leave orphaned
review events.

### Transformation Frame (TF) --- future consideration, not MVP scope

A future AI feature could transform a German term and context into
suggested meanings, explanations, example sentences, translations, or
related words. The learner would review and approve suggestions before
applying them to an entry. This transformation capability is deferred;
no AI generation is implemented in the MVP.

The same future AI workflow could involve several frames: the learner
commands generation (CBF), a service transforms the input (TF), quota
and validation rules constrain the operation (RBF), and the learner
applies selected suggestions to the vocabulary workpiece (SWF).

## 14. Future extension points (not MVP commitments)

Possible later enhancements include:

-   AI-generated suggestions for meaning, explanation, example sentence,
    and translation, always requiring learner review and approval.
-   AI-assisted word connections such as word family, similar meaning,
    opposite meaning, and common phrases/collocations. Suggestions
    should be context-sensitive and never automatically saved.
-   Additional interface and meaning languages, including Traditional
    Chinese.
-   User accounts and synchronization across devices.
-   Import/export and browser-assisted capture.
-   More sophisticated review scheduling.

If AI generation is introduced later:

-   Keep provider API keys on the server; never expose them in frontend
    code.
-   Treat generated content as a suggestion, not authoritative content.
-   Manual entry must continue to work if the provider is unavailable or
    a usage limit is reached.
-   Add server-side usage metering, rate limits, and provider-side
    spending controls before enabling the feature.
-   Do not make the MVP dependent on an AI provider.

## 15. Implementation principles for future coding work

These principles are part of the product/technical direction. Detailed
agent roles, prompts, workflow, and task assignments should live in
separate agent-instruction documents and GitHub issues.

-   Before changing an area, read its current code and tests, plus the
    spec sections, `openapi.yaml` and `_docs/testing-standards.md` that
    apply. The existing code shows what exists and how it is built;
    where it disagrees with a document, note the mismatch rather than
    silently following either. A full repository assessment is not
    repeated per task; the one in `_docs/tasks.md` §1 is the baseline.
-   Preserve the approved UI and existing working components. Do not
    rebuild the frontend from scratch without a concrete technical
    reason.
-   Treat this specification as the source of truth for product behavior
    and agreed technical constraints.
-   Derive implementation tasks and task-level acceptance criteria from
    this specification; maintain those in GitHub issues rather than
    duplicating a full issue checklist here.
-   Agree on the API contract before implementing frontend/backend
    integration.
-   Keep business logic, especially review scheduling and review
    eligibility, in backend services.
-   Use database migrations or a documented schema initialization
    approach appropriate to the chosen SQLAlchemy setup.
-   Prefer simple, readable code over premature abstraction.
-   Do not add excluded infrastructure or features "just in case."
-   Document assumptions or deviations rather than silently changing
    product behavior.

------------------------------------------------------------------------

## Scope summary

The VocabKasten MVP is a local, single-user German vocabulary collection
and review app with an English interface and English meanings. It
supports manual entry, incomplete entries, SQLite persistence, a
deterministic review schedule, automated tests, and GitHub Actions CI.

AI assistance, additional localization, authentication, cloud
deployment, and advanced learning features are future work, not part of
the MVP.
