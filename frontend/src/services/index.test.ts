// Issue #10: the app's services talk to the real backend through the HTTP client, and no
// test can reach a real network.
import { afterEach, describe, expect, it, vi } from "vitest";
import { services } from "@/services";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("app services", () => {
  it("lists entries from the backend at /api/entries", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(
        new Response("[]", { status: 200, headers: { "Content-Type": "application/json" } }),
      );
    await expect(services.listEntries()).resolves.toEqual([]);
    expect(fetchSpy).toHaveBeenCalledTimes(1);
    expect(fetchSpy.mock.calls[0]?.[0]).toBe("/api/entries");
  });
});

describe("network guard in tests", () => {
  it("rejects a request nobody spied on, naming its URL", async () => {
    await expect(fetch("/api/entries")).rejects.toThrow(
      "Unexpected network request in a test: /api/entries",
    );
  });

  it("is still in place after mocks are restored", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("[]"));
    vi.restoreAllMocks();
    await expect(fetch("/api/review-queue")).rejects.toThrow(
      "Unexpected network request in a test: /api/review-queue",
    );
  });
});
