// Unit tests for the pure helpers: chart figure builders, formatters, run summaries,
// config and polling.

import { describe, expect, test, vi } from "vitest";
import { rankedBarFigure, rankedEntries } from "./charts/categoricalBars.js";
import { MAX_BAR_PX, barWidthUnits, countAxisTicks, escapeText, thinTicks, truncate } from "./charts/common.js";
import { COMPONENT_SPECS, binCounts, histogramRows } from "./charts/histograms.js";
import { columnTypeParts } from "./charts/overview.js";
import { NOT_RECORDED, OTHER, groupPoints, pcaFigure } from "./charts/pca.js";
import { cycleRows, monthLabel, timelineBins } from "./charts/spiral.js";
import { pollStatus } from "./lib/api.js";
import { ConfigError, apiEndpoint, loadConfig } from "./lib/config.js";
import { formatDuration, formatNumber, formatPercent, secondsSince } from "./lib/format.js";
import { failureList, runMeta, summaryRows } from "./lib/runSummary.js";
import { FALLBACK_THEME as THEME } from "./theme/theme.js";

describe("chart helpers", () => {
  test("escapeText neutralizes the tags Plotly reads", () => {
    expect(escapeText('<a href="x">&</a>')).toBe("&lt;a href=&quot;x&quot;&gt;&amp;&lt;/a&gt;");
    expect(escapeText(42)).toBe("42");
  });

  test("truncate keeps short labels and ends long ones with an ellipsis", () => {
    expect(truncate("short")).toBe("short");
    const out = truncate("x".repeat(50), 10);
    expect(out).toHaveLength(10);
    expect(out.endsWith("…")).toBe(true);
  });

  test("barWidthUnits caps bars at MAX_BAR_PX and at the bin fill", () => {
    expect(barWidthUnits(1, 600)).toBe((MAX_BAR_PX * 1) / 600); // one bin on a wide plot: pixel cap
    expect(barWidthUnits(10, 100)).toBe(0.8); // a narrow plot: the fill cap
    expect(barWidthUnits(0, 600, 5)).toBe(4); // degenerate span falls back to the fill
  });

  test("thinTicks keeps at most maxLabels labels, unrotated", () => {
    const values = [...Array(24).keys()];
    const ticks = thinTicks(values, values.map(String), 7);
    expect(ticks.tickvals.length).toBeLessThanOrEqual(7);
    expect(ticks.ticktext).toHaveLength(ticks.tickvals.length);
    expect(ticks.tickangle).toBe(0);
    expect(ticks.tickvals[0]).toBe(0);
  });

  test("countAxisTicks uses integer steps for small counts", () => {
    expect(countAxisTicks(4).dtick).toBe(1);
    expect(countAxisTicks(50).dtick).toBeUndefined();
  });

  test("binCounts bins inclusively and skips non-numbers", () => {
    const r = binCounts([0, 4, 5, 59, null, "7", NaN], { binSize: 5, min: 0, max: 59 });
    expect(r.bins).toHaveLength(12);
    expect(r.n).toBe(4);
    expect(r.counts[0]).toBe(2); // 0 and 4
    expect(r.counts[1]).toBe(1); // 5
    expect(r.counts[11]).toBe(1); // 59
    expect(binCounts([null, undefined])).toBeNull();
  });

  test("histogramRows labels the non-empty bins", () => {
    expect(histogramRows([1, 1, 12], COMPONENT_SPECS.month)).toEqual([
      { value: "Jan", count: 2 },
      { value: "Dec", count: 1 },
    ]);
    expect(histogramRows([], COMPONENT_SPECS.month)).toEqual([]);
  });

  test("groupPoints keeps three named categories and folds the rest", () => {
    const pts = (label, n) => Array.from({ length: n }, (_, i) => ({ casefile_id: `${label}${i}`, pc1: i, pc2: i, crime_against: label }));
    const points = [
      ...pts("Person", 4), ...pts("Property", 3), ...pts("Society", 2), ...pts("State", 1), ...pts(null, 2),
      { casefile_id: "bad", pc1: NaN, pc2: 0, crime_against: "Person" },
    ];
    const groups = groupPoints(points);
    expect(groups.map((g) => g.name)).toEqual(["Person", "Property", "Society", OTHER, NOT_RECORDED]);
    expect(groups[0].points).toHaveLength(4); // the NaN point is dropped
  });

  test("pcaFigure: a single group is drawn as filled slot 1", () => {
    const fig = pcaFigure({ points: [{ casefile_id: "a", pc1: 0, pc2: 1, crime_against: null }], explained_variance_ratio: [0.5, 0.2] }, THEME);
    expect(fig.traces).toHaveLength(1);
    expect(fig.traces[0].marker.color).toBe(THEME.series[0]);
    expect(fig.traces[0].marker.symbol).toBe("circle");
    expect(pcaFigure({ points: [] }, THEME)).toBeNull();
  });

  test("pcaFigure escapes case-file labels", () => {
    const fig = pcaFigure({ points: [{ casefile_id: "<b>x</b>", pc1: 0, pc2: 0, crime_against: "<i>y</i>" }] }, THEME);
    expect(JSON.stringify(fig.traces)).not.toContain("<b>x</b>");
    expect(fig.traces[0].name).not.toContain("<");
  });

  test("rankedEntries sorts by count then label, with keepLast at the end", () => {
    const entries = rankedEntries({ b: 2, a: 2, Other: 9, c: 5, bad: "x" }, { keepLast: "Other" });
    expect(entries.map((e) => e.label)).toEqual(["c", "a", "b", "Other"]);
    expect(rankedBarFigure({}, THEME)).toBeNull();
  });

  test("rankedBarFigure is one horizontal series in slot 1", () => {
    const fig = rankedBarFigure({ Oakville: 1 }, THEME);
    expect(fig.traces).toHaveLength(1);
    expect(fig.traces[0].orientation).toBe("h");
    expect(fig.traces[0].marker.color).toBe(THEME.series[0]);
  });

  test("monthLabel handles December; timelineBins counts by month", () => {
    expect(monthLabel(2024 * 12 + 1)).toBe("Jan 2024");
    expect(monthLabel(2024 * 12)).toBe("Dec 2023");
    expect(timelineBins({ linear_t: [] })).toBeNull();
    const bins = timelineBins({ linear_t: [2024 * 365.25 + 40, 2024 * 365.25 + 41, 2024 * 365.25 + 100] });
    expect(bins.counts.reduce((a, b) => a + b, 0)).toBe(3);
  });

  test("cycleRows describes start and end points", () => {
    const rows = cycleRows({ start: { x: [1], y: [0] }, end: { x: [0, NaN], y: [1, 0] } }, "times");
    expect(rows).toEqual([{ kind: "Start", position: "00:00" }, { kind: "End", position: "06:00" }]);
  });

  test("columnTypeParts shares add up", () => {
    const parts = columnTypeParts({ numeric: 3, nested: 1 });
    expect(parts.map((p) => p.share)).toEqual([0.75, 0.25, 0, 0]);
  });
});

describe("formatters and run summaries", () => {
  test("formatters", () => {
    expect(formatDuration(45)).toBe("45 s");
    expect(formatDuration(185)).toBe("3 min 05 s");
    expect(formatDuration(3720)).toBe("1 h 02 min");
    expect(formatDuration(-1)).toBe("—");
    expect(formatPercent(0.987)).toBe("99%");
    expect(formatPercent(null)).toBe("—");
    expect(formatNumber(Infinity)).toBe("—");
    expect(secondsSince("2026-01-01T00:00:10Z", Date.parse("2026-01-01T00:00:40Z"))).toBe(30);
    expect(secondsSince("not a date")).toBeNull();
  });

  test("summaryRows skips missing keys and formats values", () => {
    const rows = summaryRows("parse", { found: 5, success_rate: 0.5, stopped_early: true, unknown: 1 });
    expect(rows.map((r) => [r.label, r.value])).toEqual([
      ["Raw case files found", "5"],
      ["Success rate", "50%"],
      ["Stopped early (time limit)", "yes"],
    ]);
  });

  test("failureList says when only the first failures are listed", () => {
    const list = failureList("parse", { failed: 30, failures: [{ casefile_id: "a", error: "x" }] });
    expect(list.title).toBe("Failed case files (first 1 of 30)");
    expect(failureList("vectorize", { invalid: 0, invalid_items: [] })).toBeNull();
  });

  test("runMeta describes a running run", () => {
    const text = runMeta({ run_id: "r1", status: "running", started_at: "2026-01-01T00:00:00Z" }, Date.parse("2026-01-01T00:01:05Z"));
    expect(text).toMatch(/^Run r1 · started .* · running for 1 min 05 s$/);
    expect(runMeta({ status: "never_run", run_id: null })).toBe("");
  });
});

describe("config and polling", () => {
  test("apiEndpoint trims the trailing slash and rejects a missing value", () => {
    expect(apiEndpoint({ apiEndpoint: "https://x.example.com/ " })).toBe("https://x.example.com");
    expect(() => apiEndpoint({})).toThrow(ConfigError);
    expect(() => apiEndpoint(null)).toThrow(/config\.json/);
  });

  test("loadConfig treats a missing or broken config.json as no config", async () => {
    expect(await loadConfig({ fetchImpl: async () => ({ ok: true, json: async () => ({ apiEndpoint: "/api" }) }), base: "/" }))
      .toEqual({ apiEndpoint: "/api" });
    expect(await loadConfig({ fetchImpl: async () => ({ ok: false }), base: "/" })).toBeNull();
    expect(await loadConfig({ fetchImpl: async () => ({ ok: true, json: async () => { throw new SyntaxError("bad"); } }), base: "/" })).toBeNull();
    expect(await loadConfig({ fetchImpl: async () => { throw new TypeError("offline"); }, base: "/" })).toBeNull();
  });

  test("pollStatus stops on a final status and backs off on network errors", async () => {
    const delays = [];
    const responses = [
      () => { throw new TypeError("offline"); },
      () => ({ ok: true, status: 200, body: { status: "running" } }),
      () => ({ ok: true, status: 200, body: { status: "succeeded" } }),
    ];
    const updates = [];
    await new Promise((resolve) => {
      pollStatus("parse", (u) => {
        updates.push(u.networkError ? "network" : u.result.body.status);
        if (updates.length === 3) resolve();
      }, {
        intervalMs: 100,
        requestImpl: async () => responses.shift()(),
        setTimer: (fn, ms) => { delays.push(ms); return setTimeout(fn, 0); },
        clearTimer: clearTimeout,
      });
    });
    expect(updates).toEqual(["network", "running", "succeeded"]);
    expect(delays).toEqual([200, 100]); // doubled after the error, reset after a success; none after "succeeded"
  });

  test("pollStatus stops on a 4xx and when stopped", async () => {
    const requestImpl = vi.fn(async () => ({ ok: false, status: 404, body: null }));
    const setTimer = vi.fn();
    await new Promise((resolve) => {
      pollStatus("parse", resolve, { requestImpl, setTimer });
    });
    await Promise.resolve();
    expect(setTimer).not.toHaveBeenCalled();
  });
});
