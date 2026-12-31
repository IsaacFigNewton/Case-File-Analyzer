// A mock of the pipeline API for local development (used by vite.config.js).
//
// Same routes and response shapes as the real HTTP API, under /api:
//   POST /api/parse, /api/vectorize  start a fake run: 202 {run_id, status: "queued"},
//                                    or 409 while one is queued or running
//   GET  /api/parse, /api/vectorize  the run's status; it goes queued -> running ->
//                                    succeeded (or failed, for routes in `fail`)
//   GET  /api/visualize              the chart payload, or 404 when `payload` is null
// Other methods get 405 and other paths 404, like the real handlers.

export const QUEUED_MS = 1500;
export const RUNNING_MS = 6000;
const ROUTES = new Set(["parse", "vectorize"]);

const iso = (ms) => new Date(ms).toISOString().replace(/\.\d{3}Z$/, "Z");

function newRunId(nowMs) {
  const stamp = iso(nowMs).replace(/[-:]/g, "");
  return `${stamp}-${Math.random().toString(16).slice(2, 10).padEnd(8, "0")}`;
}

/** One fake background job per route, advancing with the clock. */
export class FakeRuns {
  constructor({ fail = [], now = () => Date.now() } = {}) {
    this.fail = new Set(fail);
    this.now = now;
    this.runs = new Map();
    this.totals = { parsed: 3, unparsed: 5, vectorized: 3 };
  }

  #status(run, nowMs) {
    const elapsed = nowMs - run.queuedMs;
    if (elapsed < QUEUED_MS) return "queued";
    if (elapsed < QUEUED_MS + RUNNING_MS) return "running";
    return this.fail.has(run.route) ? "failed" : "succeeded";
  }

  /** [httpStatus, body] for POST /<route>. */
  start(route) {
    const nowMs = this.now();
    const run = this.runs.get(route);
    if (run) {
      const status = this.#status(run, nowMs);
      if (status === "queued" || status === "running") {
        return [409, { message: `a ${route} run is already in progress`, run_id: run.runId, status }];
      }
    }
    const runId = newRunId(nowMs);
    this.runs.set(route, { route, runId, queuedMs: nowMs, counted: false });
    return [202, { run_id: runId, status: "queued" }];
  }

  #summary(route, failed) {
    const seconds = RUNNING_MS / 1000;
    if (route === "parse") {
      if (failed) {
        return {
          found: 5, skipped_existing: 3, pending_before: 2, attempted: 2, parsed: 0, failed: 2, pending_after: 2,
          success_rate: 0, stopped_early: false, duration_seconds: seconds,
          failures: [
            { casefile_id: "crime-report-103", error: "RuntimeError: ThrottlingException" },
            { casefile_id: "crime-report-104", error: "ValueError: the parser returned no case file (see the function's logs)" },
          ],
        };
      }
      return {
        found: 5, skipped_existing: 3, pending_before: 2, attempted: 2, parsed: 2, failed: 0, pending_after: 0,
        success_rate: 1, stopped_early: false, failures: [], duration_seconds: seconds,
      };
    }
    if (failed) return { parsed_items: 0, invalid: 0, invalid_items: [], duration_seconds: 0.4 };
    return {
      parsed_items: 5, invalid: 0, invalid_items: [], n_casefiles: 5, n_features: 763, missing_values: 30,
      dtype_counts: { object: 711, float64: 38, int64: 14 }, object_columns: 711, written: 5, deleted_stale: 0,
      duration_seconds: seconds,
    };
  }

  #counts(route) {
    const { parsed, unparsed, vectorized } = this.totals;
    return route === "parse"
      ? { parsed_total: parsed, unparsed_total: unparsed, pending: unparsed - parsed }
      : { parsed_total: parsed, vectorized_total: vectorized };
  }

  /** The body of GET /<route>. */
  status(route) {
    const nowMs = this.now();
    const run = this.runs.get(route);
    if (!run) {
      return {
        run_id: null, status: "never_run", queued_at: null, started_at: null, finished_at: null,
        summary: null, error: null, counts: this.#counts(route),
      };
    }
    const status = this.#status(run, nowMs);
    if (status === "succeeded" && !run.counted) {
      run.counted = true;
      if (route === "parse") this.totals.parsed = this.totals.unparsed;
      else this.totals.vectorized = this.totals.parsed;
    }
    const failed = status === "failed";
    const finished = status === "succeeded" || failed;
    const startedMs = run.queuedMs + QUEUED_MS;
    return {
      run_id: run.runId,
      status,
      queued_at: iso(run.queuedMs),
      started_at: status === "queued" ? null : iso(startedMs),
      finished_at: finished ? iso(startedMs + RUNNING_MS) : null,
      summary: finished ? this.#summary(route, failed) : null,
      error: failed
        ? route === "parse" ? "all 2 attempted case files failed to parse" : "no valid parsed case files; run parse first"
        : null,
      counts: this.#counts(route),
    };
  }
}

function sendJson(res, status, body) {
  res.statusCode = status;
  res.setHeader("Content-Type", "application/json");
  res.setHeader("Cache-Control", "no-store");
  res.end(JSON.stringify(body));
}

/** Connect-style middleware answering /api/*; anything else goes to next(). */
export function createMockApi({ fail = [], payload = null, now } = {}) {
  const runs = new FakeRuns({ fail, now });
  return (req, res, next) => {
    const path = (req.url || "").split("?", 1)[0];
    if (!path.startsWith("/api/")) return next();
    const route = path.slice("/api/".length).replace(/\/+$/, "");
    const method = (req.method || "GET").toUpperCase();

    if (ROUTES.has(route)) {
      if (method === "GET") return sendJson(res, 200, runs.status(route));
      if (method === "POST") return sendJson(res, ...runs.start(route));
      return sendJson(res, 405, { message: `${method} is not supported on this route` });
    }
    if (route === "visualize") {
      if (method !== "GET") return sendJson(res, 405, { message: `${method} is not supported on this route` });
      if (!payload) return sendJson(res, 404, { message: "no vectorized case files yet: run vectorize first" });
      return sendJson(res, 200, payload);
    }
    return sendJson(res, 404, { message: "Not Found" });
  };
}
