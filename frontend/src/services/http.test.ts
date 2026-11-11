// Issue #9: the HTTP client calls the real backend (openapi.yaml) and behaves like the mock
// from the UI's point of view. fetch is spied on; no backend is needed.
import { afterEach, describe, expect, it, vi } from "vitest";
import { createHttpService, HttpError } from "./http";
import { NotFoundError, ValidationError, type VocabularyEntry } from "./types";

// Shaped like openapi.yaml's VocabularyEntry, ReviewEvent and DashboardStats examples.
const ENTRY: VocabularyEntry = {
  id: "42",
  term: "die Sehnsucht",
  meaning: "longing, yearning",
  explanation: "A deep, often wistful desire for something absent.",
  example_sentence: "Sie spürte eine tiefe Sehnsucht nach dem Meer.",
  example_translation: "She felt a deep longing for the sea.",
  created_at: "2026-11-01T09:30:00Z",
  updated_at: "2026-11-01T09:30:00Z",
  next_review_at: "2026-11-02T09:30:00Z",
  interval_days: 1,
  consecutive_remembered: 0,
};
const REVIEWED: VocabularyEntry = {
  ...ENTRY,
  updated_at: "2026-11-02T10:00:00Z",
  next_review_at: "2026-11-05T10:00:00Z",
  interval_days: 3,
  consecutive_remembered: 1,
};
const EVENTS = [
  {
    id: "7",
    vocabulary_entry_id: "42",
    reviewed_at: "2026-11-02T10:00:00Z",
    result: "remembered",
    previous_interval_days: 1,
    next_interval_days: 3,
  },
  {
    id: "8",
    vocabulary_entry_id: "43",
    reviewed_at: "2026-11-03T08:00:00Z",
    result: "again",
    previous_interval_days: null,
    next_interval_days: 1,
  },
];
const STATS = {
  total_entries: 5,
  reviewed_this_week: 2,
  weekly_activity: [
    { date: "2026-11-02", count: 3 },
    { date: "2026-11-03", count: 0 },
    { date: "2026-11-04", count: 0 },
    { date: "2026-11-05", count: 1 },
    { date: "2026-11-06", count: 0 },
    { date: "2026-11-07", count: 0 },
    { date: "2026-11-08", count: 0 },
  ],
};
const UNPROCESSABLE = {
  detail: [
    {
      loc: ["body", "term"],
      msg: "String should match pattern '\\S'",
      type: "string_pattern_mismatch",
    },
  ],
};

const BASE = "http://localhost:8000/api";

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function textResponse(status: number, body: string, contentType = "text/plain"): Response {
  return new Response(body, { status, headers: { "Content-Type": contentType } });
}

/** Spies on fetch; each call gets a fresh response from `make`. */
function stubFetch(make: () => Response = () => jsonResponse(200, [])) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async () => make());
}

function call(spy: ReturnType<typeof stubFetch>, index = 0) {
  const args = spy.mock.calls[index];
  if (!args) throw new Error(`fetch was not called ${index + 1} time(s)`);
  const [url, init] = args;
  if (typeof url !== "string") throw new Error("fetch must be called with a string URL");
  return { url, init: init ?? {} };
}

const params = (url: string) => new URL(url, "http://localhost").searchParams;

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("HTTP client requests", () => {
  const svc = () => createHttpService({ baseUrl: BASE, timeZone: () => "Europe/Berlin" });

  it.each([
    {
      name: "listEntries",
      run: () => svc().listEntries(),
      response: () => jsonResponse(200, [ENTRY]),
      method: "GET",
      url: `${BASE}/entries`,
      expected: [ENTRY],
    },
    {
      name: "getEntry",
      run: () => svc().getEntry("42"),
      response: () => jsonResponse(200, ENTRY),
      method: "GET",
      url: `${BASE}/entries/42`,
      expected: ENTRY,
    },
    {
      name: "createEntry",
      run: () => svc().createEntry({ term: "die Sehnsucht" }),
      response: () => jsonResponse(201, ENTRY),
      method: "POST",
      url: `${BASE}/entries`,
      expected: ENTRY,
    },
    {
      name: "updateEntry",
      run: () => svc().updateEntry("42", { term: "die Sehnsucht" }),
      response: () => jsonResponse(200, ENTRY),
      method: "PUT",
      url: `${BASE}/entries/42`,
      expected: ENTRY,
    },
    {
      name: "deleteEntry",
      run: () => svc().deleteEntry("42"),
      response: () => new Response(null, { status: 204 }),
      method: "DELETE",
      url: `${BASE}/entries/42`,
      expected: undefined,
    },
    {
      name: "getReviewQueue",
      run: () => svc().getReviewQueue(),
      response: () => jsonResponse(200, [ENTRY]),
      method: "GET",
      url: `${BASE}/review-queue`,
      expected: [ENTRY],
    },
    {
      name: "submitReview",
      run: () => svc().submitReview("42", "remembered"),
      response: () => jsonResponse(200, REVIEWED),
      method: "POST",
      url: `${BASE}/entries/42/reviews`,
      expected: REVIEWED,
    },
    {
      name: "listReviewEvents",
      run: () => svc().listReviewEvents(),
      response: () => jsonResponse(200, EVENTS),
      method: "GET",
      url: `${BASE}/review-events`,
      expected: EVENTS,
    },
    {
      name: "getDashboardStats",
      run: () => svc().getDashboardStats(),
      response: () => jsonResponse(200, STATS),
      method: "GET",
      url: `${BASE}/dashboard?timezone=Europe/Berlin`,
      expected: STATS,
    },
  ])("$name sends $method to its path and resolves the body", async (c) => {
    const spy = stubFetch(c.response);
    await expect(c.run()).resolves.toEqual(c.expected);
    expect(spy).toHaveBeenCalledTimes(1);
    const { url, init } = call(spy);
    expect(url).toBe(c.url);
    expect(init.method).toBe(c.method);
  });

  it("submitReview sends only the result and resolves the rescheduled entry", async () => {
    const spy = stubFetch(() => jsonResponse(200, REVIEWED));
    await expect(svc().submitReview("42", "remembered")).resolves.toEqual(REVIEWED);
    const { url, init } = call(spy);
    expect(url).toBe(`${BASE}/entries/42/reviews`);
    expect(init.method).toBe("POST");
    expect(init.body).toBe('{"result":"remembered"}');
  });

  it("sends the editable fields exactly as typed, without trimming or blank-to-null", async () => {
    const spy = stubFetch(() => jsonResponse(201, ENTRY));
    await svc().createEntry({ term: "  die Bank ", meaning: "" });
    expect(call(spy).init.body).toBe('{"term":"  die Bank ","meaning":""}');
  });

  it("update with a whole loaded entry sends only the five editable fields", async () => {
    const spy = stubFetch(() => jsonResponse(200, ENTRY));
    await svc().updateEntry("42", { ...ENTRY });
    const sent: unknown = JSON.parse(String(call(spy).init.body));
    expect(sent).toEqual({
      term: "die Sehnsucht",
      meaning: "longing, yearning",
      explanation: "A deep, often wistful desire for something absent.",
      example_sentence: "Sie spürte eine tiefe Sehnsucht nach dem Meer.",
      example_translation: "She felt a deep longing for the sea.",
    });
  });

  it("update keeps nulls the learner cleared", async () => {
    const spy = stubFetch(() => jsonResponse(200, ENTRY));
    await svc().updateEntry("42", { term: "Feierabend machen", meaning: null });
    expect(call(spy).init.body).toBe('{"term":"Feierabend machen","meaning":null}');
  });

  it("percent-encodes IDs in the path", async () => {
    const spy = stubFetch(() => jsonResponse(200, ENTRY));
    await svc().getEntry("a/b");
    await svc().getEntry("Äpfel");
    expect(call(spy, 0).url).toBe(`${BASE}/entries/a%2Fb`);
    expect(call(spy, 1).url).toBe(`${BASE}/entries/%C3%84pfel`);
  });

  it.each(["", ".", ".."])(
    "ID %j sends no request: getEntry is null, the rest NotFoundError",
    async (id) => {
      const spy = stubFetch(() => jsonResponse(200, [ENTRY]));
      const s = svc();
      await expect(s.getEntry(id)).resolves.toBeNull();
      await expect(s.updateEntry(id, { term: "die Straße" })).rejects.toBeInstanceOf(NotFoundError);
      await expect(s.deleteEntry(id)).rejects.toBeInstanceOf(NotFoundError);
      await expect(s.submitReview(id, "again")).rejects.toBeInstanceOf(NotFoundError);
      expect(spy).not.toHaveBeenCalled();
    },
  );

  it("POST and PUT send JSON content type; GET and DELETE send no body or headers", async () => {
    const spy = stubFetch(() => jsonResponse(200, ENTRY));
    const s = svc();
    await s.createEntry({ term: "Äpfel" });
    await s.updateEntry("42", { term: "Äpfel" });
    await s.submitReview("42", "again");
    for (const i of [0, 1, 2]) {
      expect(call(spy, i).init.headers).toEqual({ "Content-Type": "application/json" });
    }

    spy.mockImplementation(async () => jsonResponse(200, [ENTRY]));
    await s.listEntries();
    await s.getReviewQueue();
    spy.mockImplementation(async () => new Response(null, { status: 204 }));
    await s.deleteEntry("42");
    for (const i of [3, 4, 5]) {
      const { init } = call(spy, i);
      expect(init.body).toBeUndefined();
      expect(init.headers).toBeUndefined();
    }
  });
});

describe("HTTP client base URL", () => {
  it.each([undefined, "", "   "])(
    "defaults to the relative /api when VITE_API_BASE_URL is %j",
    async (value) => {
      vi.stubEnv("VITE_API_BASE_URL", value);
      const spy = stubFetch();
      await createHttpService().listEntries();
      expect(call(spy).url).toBe("/api/entries");
    },
  );

  it("uses VITE_API_BASE_URL when set", async () => {
    vi.stubEnv("VITE_API_BASE_URL", "http://localhost:8000/api");
    const spy = stubFetch();
    await createHttpService().listEntries();
    expect(call(spy).url).toBe("http://localhost:8000/api/entries");
  });

  it("a baseUrl option wins over VITE_API_BASE_URL and the default", async () => {
    vi.stubEnv("VITE_API_BASE_URL", "http://localhost:8000/api");
    const spy = stubFetch();
    await createHttpService({ baseUrl: "http://127.0.0.1:9000/api" }).listEntries();
    expect(call(spy).url).toBe("http://127.0.0.1:9000/api/entries");
  });

  it.each([
    ["/api/", "/api/entries"],
    ["http://localhost:8000/api/", "http://localhost:8000/api/entries"],
  ])("a trailing slash in %s doesn't double the slash", async (base, expected) => {
    const spy = stubFetch();
    await createHttpService({ baseUrl: base }).listEntries();
    vi.stubEnv("VITE_API_BASE_URL", base);
    await createHttpService().listEntries();
    expect(call(spy, 0).url).toBe(expected);
    expect(call(spy, 1).url).toBe(expected);
  });

  it("reads the base URL when the service is created", async () => {
    vi.stubEnv("VITE_API_BASE_URL", "http://localhost:8000/api");
    const s = createHttpService();
    vi.stubEnv("VITE_API_BASE_URL", "http://elsewhere/api");
    const spy = stubFetch();
    await s.listEntries();
    expect(call(spy).url).toBe("http://localhost:8000/api/entries");
  });

  it("creating the service makes no request and doesn't touch window", () => {
    const spy = stubFetch();
    const touched: PropertyKey[] = [];
    const watched = new Proxy(
      {},
      {
        get: (_, key) => void touched.push(key),
        has: (_, key) => touched.push(key) < 0,
      },
    );
    vi.stubGlobal("window", watched);
    createHttpService();
    createHttpService({ baseUrl: BASE });
    expect(spy).not.toHaveBeenCalled();
    expect(touched).toEqual([]);
  });
});

describe("HTTP client search and filter parameters", () => {
  const svc = () => createHttpService({ baseUrl: BASE });

  it.each([undefined, "", "   "])("listEntries(%j) sends no search parameter", async (search) => {
    const spy = stubFetch();
    await svc().listEntries(search);
    expect(call(spy).url).toBe(`${BASE}/entries`);
  });

  it.each(["Äpfel & Birnen", "a+b", "100%", "#1", "Straße", " Äpfel "])(
    "search %j arrives intact and untrimmed",
    async (search) => {
      const spy = stubFetch();
      await svc().listEntries(search);
      const sent = params(call(spy).url);
      expect(sent.get("search")).toBe(search);
      expect([...sent.keys()]).toEqual(["search"]);
    },
  );

  it("listReviewEvents() sends no entry_id and resolves every event", async () => {
    const spy = stubFetch(() => jsonResponse(200, EVENTS));
    await expect(svc().listReviewEvents()).resolves.toEqual(EVENTS);
    expect(call(spy).url).toBe(`${BASE}/review-events`);
  });

  it.each(["", "   "])(
    "listReviewEvents(%j) rejects with ValidationError and sends nothing",
    async (id) => {
      const spy = stubFetch();
      await expect(svc().listReviewEvents(id)).rejects.toBeInstanceOf(ValidationError);
      expect(spy).not.toHaveBeenCalled();
    },
  );

  it('listReviewEvents("42") filters by entry_id', async () => {
    const spy = stubFetch(() => jsonResponse(200, [EVENTS[0]]));
    await svc().listReviewEvents("42");
    expect(call(spy).url).toBe(`${BASE}/review-events?entry_id=42`);
  });
});

describe("HTTP client dashboard time zone", () => {
  it("sends the browser's zone, read on each call and encoded intact", async () => {
    const spy = stubFetch(() => jsonResponse(200, STATS));
    const s = createHttpService({ baseUrl: BASE });
    const resolved = vi.spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions");

    resolved.mockReturnValue({
      timeZone: "America/Argentina/Buenos_Aires",
    } as Intl.ResolvedDateTimeFormatOptions);
    await s.getDashboardStats();
    resolved.mockReturnValue({ timeZone: "Asia/Calcutta" } as Intl.ResolvedDateTimeFormatOptions);
    await s.getDashboardStats();

    expect(params(call(spy, 0).url).get("timezone")).toBe("America/Argentina/Buenos_Aires");
    expect(params(call(spy, 1).url).get("timezone")).toBe("Asia/Calcutta");
  });

  it("sends the zone from the timeZone option", async () => {
    const spy = stubFetch(() => jsonResponse(200, STATS));
    await createHttpService({ baseUrl: BASE, timeZone: () => "Europe/Berlin" }).getDashboardStats();
    expect(call(spy).url).toBe(`${BASE}/dashboard?timezone=Europe/Berlin`);
    expect(params(call(spy).url).get("timezone")).toBe("Europe/Berlin");
  });

  it.each(["", undefined, "Etc/Unknown"])(
    "omits timezone when the detected zone is %j",
    async (zone) => {
      const spy = stubFetch(() => jsonResponse(200, STATS));
      await createHttpService({ baseUrl: BASE, timeZone: () => zone }).getDashboardStats();
      expect(call(spy).url).toBe(`${BASE}/dashboard`);
    },
  );

  it("omits timezone when the browser reports none", async () => {
    vi.spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions").mockReturnValue(
      {} as Intl.ResolvedDateTimeFormatOptions,
    );
    const spy = stubFetch(() => jsonResponse(200, STATS));
    await createHttpService({ baseUrl: BASE }).getDashboardStats();
    expect(call(spy).url).toBe(`${BASE}/dashboard`);
  });

  it("a rejected zone (422) is a ValidationError and isn't retried", async () => {
    const spy = stubFetch(() =>
      jsonResponse(422, {
        detail: [{ loc: ["query", "timezone"], msg: "Unknown time zone", type: "value_error" }],
      }),
    );
    await expect(
      createHttpService({ baseUrl: BASE, timeZone: () => "Mars/Olympus" }).getDashboardStats(),
    ).rejects.toBeInstanceOf(ValidationError);
    expect(spy).toHaveBeenCalledTimes(1);
  });
});

describe("HTTP client responses and errors", () => {
  const svc = () => createHttpService({ baseUrl: BASE });

  it.each([
    ["the backend's detail", () => jsonResponse(404, { detail: "Entry not found" })],
    ["an empty body", () => new Response(null, { status: 404 })],
    ["a non-JSON body", () => textResponse(404, "<h1>Not Found</h1>", "text/html")],
  ])("getEntry resolves null on a 404 with %s", async (_, make) => {
    stubFetch(make);
    await expect(svc().getEntry("999999")).resolves.toBeNull();
  });

  it("update, delete and review reject with NotFoundError on a 404", async () => {
    stubFetch(() => jsonResponse(404, { detail: "Entry not found" }));
    const s = svc();
    await expect(s.updateEntry("999999", { term: "die Straße" })).rejects.toBeInstanceOf(
      NotFoundError,
    );
    await expect(s.deleteEntry("999999")).rejects.toBeInstanceOf(NotFoundError);
    await expect(s.submitReview("999999", "again")).rejects.toBeInstanceOf(NotFoundError);
  });

  it("reviewing an incomplete entry (409) rejects with ValidationError", async () => {
    stubFetch(() => jsonResponse(409, { detail: "Incomplete entries cannot be reviewed" }));
    const result = svc().submitReview("42", "remembered");
    await expect(result).rejects.toBeInstanceOf(ValidationError);
    await expect(result).rejects.toThrow("Incomplete entries cannot be reviewed");
  });

  it("create and update reject with ValidationError on FastAPI's 422", async () => {
    stubFetch(() => jsonResponse(422, UNPROCESSABLE));
    const s = svc();
    await expect(s.createEntry({ term: "   " })).rejects.toBeInstanceOf(ValidationError);
    await expect(s.updateEntry("42", { term: "" })).rejects.toBeInstanceOf(ValidationError);
  });

  it.each([
    ["listEntries", () => createHttpService({ baseUrl: BASE }).listEntries()],
    ["getEntry", () => createHttpService({ baseUrl: BASE }).getEntry("42")],
    ["createEntry", () => createHttpService({ baseUrl: BASE }).createEntry({ term: "Äpfel" })],
  ])("a plain-text 500 rejects %s with a generic HttpError", async (_, run) => {
    stubFetch(() => textResponse(500, "Internal Server Error"));
    const error: unknown = await run().catch((e: unknown) => e);
    expect(error).toBeInstanceOf(HttpError);
    expect(error).not.toBeInstanceOf(ValidationError);
    expect(error).not.toBeInstanceOf(NotFoundError);
    expect(error).not.toBeInstanceOf(SyntaxError);
    expect((error as HttpError).status).toBe(500);
  });

  it.each([400, 502])(
    "status %i rejects with neither ValidationError nor NotFoundError",
    async (status) => {
      stubFetch(() => jsonResponse(status, { detail: "Bad gateway" }));
      const error: unknown = await svc()
        .getReviewQueue()
        .catch((e: unknown) => e);
      expect(error).toBeInstanceOf(HttpError);
      expect(error).not.toBeInstanceOf(ValidationError);
      expect(error).not.toBeInstanceOf(NotFoundError);
    },
  );

  it("a failed fetch rejects lists and stats instead of resolving empty", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
    const s = svc();
    for (const run of [() => s.listEntries(), () => s.getDashboardStats()]) {
      const error: unknown = await run().catch((e: unknown) => e);
      expect(error).toBeInstanceOf(Error);
      expect(error).not.toBeInstanceOf(ValidationError);
      expect(error).not.toBeInstanceOf(NotFoundError);
    }
  });

  it("deleteEntry resolves undefined on a 204 without reading the body", async () => {
    const response = new Response(null, { status: 204 });
    const json = vi.spyOn(response, "json");
    const text = vi.spyOn(response, "text");
    vi.spyOn(globalThis, "fetch").mockResolvedValue(response);
    await expect(svc().deleteEntry("42")).resolves.toBeUndefined();
    expect(json).not.toHaveBeenCalled();
    expect(text).not.toHaveBeenCalled();
  });

  it("a 200 HTML page (base URL pointing at the dev server) rejects list and get", async () => {
    const html = () =>
      textResponse(200, "<!doctype html><html><body>app</body></html>", "text/html");
    stubFetch(html);
    await expect(svc().listEntries()).rejects.toBeInstanceOf(HttpError);
    await expect(svc().getEntry("42")).rejects.toBeInstanceOf(HttpError);
  });

  it.each([
    ["a JSON string for a list", () => svc().listEntries(), '"<html>"'],
    ["an object for a list", () => svc().getReviewQueue(), "{}"],
    ["a list for an entry", () => svc().getEntry("42"), "[]"],
    ["null for stats", () => svc().getDashboardStats(), "null"],
    ["invalid JSON", () => svc().listEntries(), "not json"],
  ])("a 200 with %s rejects", async (_, run, body) => {
    stubFetch(() => textResponse(200, body, "application/json"));
    await expect(run()).rejects.toBeInstanceOf(HttpError);
  });

  it("uses a string detail as the message", async () => {
    stubFetch(() => jsonResponse(404, { detail: "Entry not found" }));
    await expect(svc().deleteEntry("999999")).rejects.toThrow(/^Entry not found$/);
  });

  it("otherwise names the method, path and status, never the request body", async () => {
    stubFetch(() => textResponse(500, "Internal Server Error"));
    await expect(svc().listEntries("Äpfel")).rejects.toThrow(/^GET \/entries failed with 500$/);

    stubFetch(() => jsonResponse(422, UNPROCESSABLE));
    const error: unknown = await svc()
      .createEntry({ term: "Feierabend machen", meaning: "geheim" })
      .catch((e: unknown) => e);
    expect((error as Error).message).toBe("POST /entries failed with 422");
    expect((error as Error).message).not.toContain("Feierabend");
  });
});

describe("HTTP client credentials", () => {
  it("no request sends Authorization or other custom headers, and none sends cookies to another origin", async () => {
    const spy = stubFetch(() => jsonResponse(200, ENTRY));
    const s = createHttpService({ baseUrl: BASE, timeZone: () => "Europe/Berlin" });
    await s.getEntry("42");
    await s.createEntry({ term: "Äpfel" });
    await s.updateEntry("42", { term: "Äpfel" });
    await s.submitReview("42", "remembered");
    await s.getDashboardStats();
    spy.mockImplementation(async () => jsonResponse(200, []));
    await s.listEntries("Straße");
    await s.getReviewQueue();
    await s.listReviewEvents("42");
    spy.mockImplementation(async () => new Response(null, { status: 204 }));
    await s.deleteEntry("42");

    expect(spy).toHaveBeenCalledTimes(9);
    for (let i = 0; i < 9; i++) {
      const { init } = call(spy, i);
      expect(init.credentials).toBe("same-origin");
      const headers = new Headers(init.headers);
      expect(headers.has("Authorization")).toBe(false);
      expect([...headers.keys()].filter((name) => name !== "content-type")).toEqual([]);
    }
  });
});
