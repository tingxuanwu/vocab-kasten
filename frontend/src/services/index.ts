// Single entry point for all backend calls. The app talks to the real backend through the
// HTTP client; routes import `services` and `queryKeys` from here only.
import { createHttpService } from "./http";
import type { VocabService } from "./types";

export * from "./types";
export { HttpError } from "./http";

export const services: VocabService = createHttpService();

export const queryKeys = {
  entries: (search = "") => ["entries", search] as const,
  entry: (id: string) => ["entry", id] as const,
  queue: ["queue"] as const,
  stats: ["stats"] as const,
  all: ["entries"] as const,
};
