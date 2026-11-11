// HTTP implementation of VocabService against the real backend (openapi.yaml).
// Selected by services/index.ts; component tests replace it with an in-memory double.
import {
  NotFoundError,
  ValidationError,
  type DashboardStats,
  type EntryInput,
  type ReviewEvent,
  type ReviewResult,
  type VocabService,
  type VocabularyEntry,
} from "./types";

export interface HttpServiceOptions {
  /** Overrides VITE_API_BASE_URL and the default relative `/api`. */
  baseUrl?: string;
  /** Returns the IANA time zone sent to the dashboard. Defaults to the browser's zone. */
  timeZone?: () => string | undefined;
}

/** A failed request that is neither a validation error nor a missing entry. */
export class HttpError extends Error {
  /** The response status, or null when no response arrived (backend down, CORS, DNS). */
  readonly status: number | null;

  constructor(message: string, status: number | null, options?: { cause?: unknown }) {
    super(message, options);
    this.name = "HttpError";
    this.status = status;
  }
}

const DEFAULT_BASE_URL = "/api";
const EDITABLE_FIELDS = [
  "term",
  "meaning",
  "explanation",
  "example_sentence",
  "example_translation",
] as const;
// What browsers report when they can't determine the zone.
const UNKNOWN_TIME_ZONE = "Etc/Unknown";

type Method = "GET" | "POST" | "PUT" | "DELETE";
type Shape = "array" | "object";

interface RequestSpec {
  method: Method;
  path: string;
  query?: URLSearchParams;
  body?: unknown;
}

const hasText = (value: string | undefined): value is string =>
  value !== undefined && value.trim() !== "";

function resolveBaseUrl(override: string | undefined): string {
  const fromEnv: unknown = import.meta.env["VITE_API_BASE_URL"];
  const env = typeof fromEnv === "string" ? fromEnv : undefined;
  const base = hasText(override) ? override : hasText(env) ? env : DEFAULT_BASE_URL;
  return base.trim().replace(/\/+$/, "");
}

function browserTimeZone(): string | undefined {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone;
  } catch {
    return undefined;
  }
}

/** Path segment for an entry ID, or null when the ID can't name an entry in a URL path. */
function entryPath(id: string, suffix = ""): string | null {
  if (id === "" || id === "." || id === "..") return null;
  return `/entries/${encodeURIComponent(id)}${suffix}`;
}

function editableFields(input: EntryInput): Partial<EntryInput> {
  const body: Record<string, unknown> = {};
  for (const field of EDITABLE_FIELDS) {
    if (input[field] !== undefined) body[field] = input[field];
  }
  return body as Partial<EntryInput>;
}

async function readErrorDetail(response: Response): Promise<string | undefined> {
  try {
    const text = await response.text();
    const parsed: unknown = JSON.parse(text);
    if (parsed !== null && typeof parsed === "object" && "detail" in parsed) {
      const detail = (parsed as { detail: unknown }).detail;
      if (typeof detail === "string" && detail.trim() !== "") return detail;
    }
  } catch {
    // Empty, plain-text or HTML error body: fall back to the generic message.
  }
  return undefined;
}

function matchesShape(value: unknown, shape: Shape): boolean {
  if (shape === "array") return Array.isArray(value);
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

export function createHttpService(options: HttpServiceOptions = {}): VocabService {
  const baseUrl = resolveBaseUrl(options.baseUrl);
  const timeZone = options.timeZone ?? browserTimeZone;

  async function send(spec: RequestSpec): Promise<Response> {
    const label = `${spec.method} ${spec.path}`;
    // "/" is legal in a query string; keep it readable (`timezone=Europe/Berlin`).
    const query = spec.query?.toString().replace(/%2F/gi, "/");
    const url = `${baseUrl}${spec.path}${query ? `?${query}` : ""}`;
    const init: RequestInit = { method: spec.method, credentials: "same-origin" };
    if (spec.body !== undefined) {
      init.headers = { "Content-Type": "application/json" };
      init.body = JSON.stringify(spec.body);
    }

    let response: Response;
    try {
      response = await fetch(url, init);
    } catch (cause) {
      const reason = cause instanceof Error ? cause.message : String(cause);
      throw new HttpError(`${label} failed: ${reason}`, null, { cause });
    }
    if (response.ok) return response;

    const message = (await readErrorDetail(response)) ?? `${label} failed with ${response.status}`;
    if (response.status === 404) throw new NotFoundError(message);
    if (response.status === 409 || response.status === 422) throw new ValidationError(message);
    throw new HttpError(message, response.status);
  }

  async function json<T>(spec: RequestSpec, shape: Shape): Promise<T> {
    const response = await send(spec);
    const label = `${spec.method} ${spec.path}`;
    const contentType = response.headers.get("Content-Type") ?? "";
    if (!contentType.toLowerCase().includes("json")) {
      throw new HttpError(
        `${label} returned ${contentType || "no content type"} instead of JSON`,
        response.status,
      );
    }
    let parsed: unknown;
    try {
      parsed = await response.json();
    } catch (cause) {
      throw new HttpError(`${label} returned a body that isn't valid JSON`, response.status, {
        cause,
      });
    }
    if (!matchesShape(parsed, shape)) {
      throw new HttpError(`${label} returned JSON that isn't an ${shape}`, response.status);
    }
    return parsed as T;
  }

  function requirePath(id: string, suffix?: string): string {
    const path = entryPath(id, suffix);
    if (path === null) throw new NotFoundError("Entry not found");
    return path;
  }

  return {
    async listEntries(search) {
      const query = hasText(search) ? new URLSearchParams({ search }) : undefined;
      return json<VocabularyEntry[]>(
        { method: "GET", path: "/entries", ...(query && { query }) },
        "array",
      );
    },

    async getEntry(id) {
      const path = entryPath(id);
      if (path === null) return null;
      try {
        return await json<VocabularyEntry>({ method: "GET", path }, "object");
      } catch (error) {
        if (error instanceof NotFoundError) return null;
        throw error;
      }
    },

    async createEntry(input) {
      return json<VocabularyEntry>(
        { method: "POST", path: "/entries", body: editableFields(input) },
        "object",
      );
    },

    async updateEntry(id, input) {
      return json<VocabularyEntry>(
        { method: "PUT", path: requirePath(id), body: editableFields(input) },
        "object",
      );
    },

    async deleteEntry(id) {
      // 204 has no body; don't read it.
      await send({ method: "DELETE", path: requirePath(id) });
    },

    async getReviewQueue() {
      return json<VocabularyEntry[]>({ method: "GET", path: "/review-queue" }, "array");
    },

    async submitReview(id, result: ReviewResult) {
      return json<VocabularyEntry>(
        { method: "POST", path: requirePath(id, "/reviews"), body: { result } },
        "object",
      );
    },

    async listReviewEvents(entryId) {
      if (entryId !== undefined && !hasText(entryId)) {
        throw new ValidationError("Review events can't be filtered by a blank entry ID");
      }
      const query = entryId !== undefined ? new URLSearchParams({ entry_id: entryId }) : undefined;
      return json<ReviewEvent[]>(
        { method: "GET", path: "/review-events", ...(query && { query }) },
        "array",
      );
    },

    async getDashboardStats() {
      const zone = timeZone();
      const query =
        hasText(zone) && zone !== UNKNOWN_TIME_ZONE
          ? new URLSearchParams({ timezone: zone })
          : undefined;
      return json<DashboardStats>(
        { method: "GET", path: "/dashboard", ...(query && { query }) },
        "object",
      );
    },
  };
}
