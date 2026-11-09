import { QueryClient } from "@tanstack/react-query";
import { createRouter } from "@tanstack/react-router";
import { HttpError } from "@/services";
import { routeTree } from "./routeTree.gen";

/**
 * Retries a failed query once, and only when the failure may be temporary: no response
 * (backend down) or a 5xx. A 404, 409 or 422 gives the same answer when asked again.
 */
export function shouldRetryQuery(failureCount: number, error: unknown): boolean {
  if (failureCount >= 1 || !(error instanceof HttpError)) return false;
  return error.status === null || error.status >= 500;
}

export const getRouter = () => {
  // One client per request: a module-level QueryClient leaks cached data between SSR requests.
  // Mutations keep TanStack's default of no retry.
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: shouldRetryQuery } } });

  const router = createRouter({
    routeTree,
    context: { queryClient },
    scrollRestoration: true,
    // Lets Query own freshness; set caching defaults on the QueryClient, not the router.
    defaultPreloadStaleTime: 0,
  });

  return router;
};
