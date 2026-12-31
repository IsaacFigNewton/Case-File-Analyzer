import { describe, expect, test } from "vitest";
import { FakeRuns, QUEUED_MS, RUNNING_MS, createMockApi } from "./mockApi.js";

function clock(start = Date.UTC(2026, 11, 30, 12)) {
  let t = start;
  return { now: () => t, advance: (ms) => { t += ms; } };
}

function call(api, method, url) {
  const res = { statusCode: 0, headers: {}, body: null, setHeader(k, v) { this.headers[k] = v; }, end(b) { this.body = JSON.parse(b); } };
  let passed = false;
  api({ method, url }, res, () => { passed = true; });
  return passed ? null : res;
}

describe("FakeRuns", () => {
  test("a run goes queued, running, succeeded, and updates the counts", () => {
    const c = clock();
    const runs = new FakeRuns({ now: c.now });
    expect(runs.status("parse").status).toBe("never_run");

    const [code, body] = runs.start("parse");
    expect(code).toBe(202);
    expect(body.status).toBe("queued");
    expect(runs.start("parse")[0]).toBe(409);

    c.advance(QUEUED_MS);
    expect(runs.status("parse").status).toBe("running");
    c.advance(RUNNING_MS);
    const done = runs.status("parse");
    expect(done.status).toBe("succeeded");
    expect(done.summary.parsed).toBe(2);
    expect(done.counts.pending).toBe(0);
    expect(runs.start("parse")[0]).toBe(202); // a finished run doesn't block a new one
  });

  test("failing routes end failed, with an error and failures", () => {
    const c = clock();
    const runs = new FakeRuns({ fail: ["parse"], now: c.now });
    runs.start("parse");
    c.advance(QUEUED_MS + RUNNING_MS);
    const state = runs.status("parse");
    expect(state.status).toBe("failed");
    expect(state.error).toMatch(/failed to parse/);
    expect(state.summary.failures).toHaveLength(2);
  });
});

describe("createMockApi", () => {
  test("routes, methods and the visualize payload", () => {
    const api = createMockApi({ payload: { n_casefiles: 5 } });
    expect(call(api, "GET", "/index.html")).toBeNull();
    expect(call(api, "GET", "/api/parse").body.status).toBe("never_run");
    expect(call(api, "POST", "/api/vectorize").statusCode).toBe(202);
    expect(call(api, "DELETE", "/api/parse").statusCode).toBe(405);
    expect(call(api, "GET", "/api/visualize?x=1").body).toEqual({ n_casefiles: 5 });
    expect(call(api, "POST", "/api/visualize").statusCode).toBe(405);
    expect(call(api, "GET", "/api/nope").statusCode).toBe(404);
    expect(call(api, "GET", "/api/parse").headers["Cache-Control"]).toBe("no-store");
  });

  test("no payload means 404 on visualize", () => {
    const res = call(createMockApi({ payload: null }), "GET", "/api/visualize");
    expect(res.statusCode).toBe(404);
    expect(res.body.message).toMatch(/run vectorize first/);
  });
});
