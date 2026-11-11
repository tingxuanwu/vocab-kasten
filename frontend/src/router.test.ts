// Issue #10: the app's QueryClient retries a failed query once, and only when the failure
// may be temporary.
import type { QueryClient } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";
import { HttpError, NotFoundError, ValidationError } from "@/services";
import { getRouter, shouldRetryQuery } from "@/router";

describe("query retry rule", () => {
  it.each([null, 500, 502, 503])("retries once after an HttpError with status %s", (status) => {
    const error = new HttpError("GET /entries failed", status);
    expect(shouldRetryQuery(0, error)).toBe(true);
    expect(shouldRetryQuery(1, error)).toBe(false);
  });

  it.each([
    ["a NotFoundError", new NotFoundError("Entry not found")],
    ["a ValidationError", new ValidationError("Invalid time zone")],
    ["an HttpError 400", new HttpError("Bad request", 400)],
    ["an HttpError 499", new HttpError("Client closed", 499)],
    ["a plain Error", new Error("Unbekannt")],
  ])("doesn't retry %s", (_name, error) => {
    expect(shouldRetryQuery(0, error)).toBe(false);
  });

  it("is the app's default for queries; mutations keep no retry", () => {
    const { queryClient } = getRouter().options.context as { queryClient: QueryClient };
    const defaults = queryClient.getDefaultOptions();
    expect(defaults.queries?.retry).toBe(shouldRetryQuery);
    expect(defaults.mutations?.retry).toBeUndefined();
  });
});
