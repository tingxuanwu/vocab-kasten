// Single entry point for all backend calls. Swap the implementation here
// (e.g. an HTTP client to a real API) without touching any UI code.
import { createMockService } from "./mock";
import type { VocabService } from "./types";

export * from "./types";

export const services: VocabService = createMockService({
  storageKey: "vocabkasten.mock.v1",
  seed: true,
  latencyMs: 150,
});

export const queryKeys = {
  entries: (search = "") => ["entries", search] as const,
  entry: (id: string) => ["entry", id] as const,
  queue: ["queue"] as const,
  stats: ["stats"] as const,
  all: ["entries"] as const,
};
