// The `test` every spec imports. Before each test the database is emptied through the API and
// the backend's clock is set back to the real time, so each test passes alone and in any order.
import { test as base, expect } from "@playwright/test";
import { Api } from "./api";
import { resetClock } from "./clock";
import { BASE_URL, assertStackConfirmed } from "./env";

export const test = base.extend<{ api: Api; cleanState: void }>({
  api: async ({ playwright, baseURL }, use) => {
    // Only against the stack global setup started and checked: every test deletes all entries.
    assertStackConfirmed(baseURL);
    const request = await playwright.request.newContext({ baseURL: BASE_URL });
    await use(new Api(request));
    await request.dispose();
  },
  cleanState: [
    async ({ api }, use) => {
      resetClock();
      await api.deleteAllEntries();
      await use();
    },
    { auto: true },
  ],
});

export { expect };
