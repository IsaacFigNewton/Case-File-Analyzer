// Test helper: a fetch() backed by the dev mock API (mock/mockApi.js), on a clock
// the test moves by hand, so run states change exactly when the test says so.

import { vi } from "vitest";
import { createMockApi } from "../../mock/mockApi.js";

export function fakeApi({ fail = [], payload = null } = {}) {
  let t = Date.UTC(2026, 11, 30, 12);
  const api = createMockApi({ fail, payload, now: () => t });

  const fetch = vi.fn(async (url, { method = "GET" } = {}) => {
    const res = {
      statusCode: 200,
      body: "",
      setHeader() {},
      end(text) { this.body = text; },
    };
    api({ method, url: String(url) }, res, () => {
      res.statusCode = 404;
      res.body = JSON.stringify({ message: "Not Found" });
    });
    return {
      status: res.statusCode,
      ok: res.statusCode >= 200 && res.statusCode < 300,
      json: async () => JSON.parse(res.body),
    };
  });

  return {
    fetch,
    advance: (ms) => { t += ms; },
    /** Call the API directly (e.g. to start a run "from another tab"). */
    post: (route) => fetch(`/api/${route}`, { method: "POST" }),
  };
}
