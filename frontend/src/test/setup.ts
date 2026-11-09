import "@testing-library/jest-dom/vitest";

Object.defineProperty(window, "scrollTo", {
  writable: true,
  value: () => {},
});

Object.defineProperty(window, "matchMedia", {
  writable: true,
  value: (query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => {},
  }),
});

// No test talks to a real backend. A plain assignment, not vi.spyOn, so vi.restoreAllMocks()
// can't undo it; tests that need fetch spy on it themselves (http.test.ts).
globalThis.fetch = ((input: RequestInfo | URL) => {
  const url = input instanceof Request ? input.url : String(input);
  return Promise.reject(new Error(`Unexpected network request in a test: ${url}`));
}) as typeof fetch;
