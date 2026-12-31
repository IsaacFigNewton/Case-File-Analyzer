// Column histograms of small whole-number values: agent counts per case file, and
// date (month/day/year) and time (hour/minute) components. Every bin in the range
// is shown, empty ones included, so gaps read as gaps.

import { MONTHS, axis, barWidthUnits, baseLayout, countAxisTicks, thinTicks } from "./common.js";

/**
 * Count values into bins of `binSize` from `min` to `max` (inclusive; defaults to the
 * data's range). Nulls and non-numbers are skipped. Returns null if nothing counts.
 */
export function binCounts(values, { binSize = 1, min = null, max = null } = {}) {
  const numbers = (values || []).filter((v) => typeof v === "number" && Number.isFinite(v));
  if (numbers.length === 0) return null;
  const lo = Math.floor((min ?? Math.min(...numbers)) / binSize) * binSize;
  const hi = Math.floor((max ?? Math.max(...numbers)) / binSize) * binSize;
  const bins = [];
  for (let start = lo; start <= hi; start += binSize) bins.push(start);
  const counts = bins.map(() => 0);
  for (const v of numbers) {
    const index = Math.round((Math.floor(v / binSize) * binSize - lo) / binSize);
    if (index >= 0 && index < counts.length) counts[index] += 1;
  }
  return { bins, counts, n: numbers.length };
}

/** Binning and tick labels for each component the payload carries. */
export const COMPONENT_SPECS = {
  month: { title: "Month", min: 1, max: 12, tick: (b) => MONTHS[b - 1] },
  day: { title: "Day of month", min: 1, max: 31 },
  year: { title: "Year" },
  hour: { title: "Hour", min: 0, max: 23, tick: (b) => String(b).padStart(2, "0") },
  minute: { title: "Minute (5-minute bins)", min: 0, max: 59, binSize: 5, tick: (b) => `:${String(b).padStart(2, "0")}` },
  victim_person_count: { title: "Victims (people)", min: 0 },
  suspect_person_count: { title: "Suspects (people)", min: 0 },
  victim_organization_count: { title: "Victims (organizations)", min: 0 },
  suspect_organization_count: { title: "Suspects (organizations)", min: 0 },
};

/** Tick label for a bin start under `spec`. */
export function binLabel(bin, spec = {}) {
  return spec.tick ? spec.tick(bin) : String(bin);
}

/** Table rows for the non-empty bins: [{value, count}]. */
export function histogramRows(values, spec = {}) {
  const binned = binCounts(values, spec);
  if (!binned) return [];
  return binned.bins
    .map((bin, i) => ({ value: binLabel(bin, spec), count: binned.counts[i] }))
    .filter((row) => row.count > 0);
}

/** Plotly figure for one histogram, or null when there are no values. */
export function histogramFigure(values, theme, spec = {}, { plotWidthPx = 260, unit = "values" } = {}) {
  const binned = binCounts(values, spec);
  if (!binned) return null;
  const { bins, counts } = binned;
  const ticktext = bins.map((b) => binLabel(b, spec));
  const max = Math.max(...counts, 1);
  const binSize = spec.binSize || 1;
  const range = [bins[0] - binSize / 2, bins[bins.length - 1] + binSize / 2];

  const trace = {
    type: "bar",
    x: bins,
    y: counts,
    width: barWidthUnits(range[1] - range[0], plotWidthPx, binSize),
    marker: { color: theme.series[0] },
    customdata: ticktext,
    hovertemplate: `<b>%{y:,}</b> ${unit}<br>${spec.title || ""}: %{customdata}<extra></extra>`,
  };
  const layout = baseLayout(theme, {
    height: 190,
    margin: { l: 8, r: 8, t: 4, b: 8 },
    xaxis: axis(theme, { type: "linear", showgrid: false, zeroline: false, ticks: "", ...thinTicks(bins, ticktext), range }),
    yaxis: axis(theme, { rangemode: "tozero", range: [0, max * 1.1], ...countAxisTicks(max) }),
  });
  return { traces: [trace], layout, binned, ticktext };
}
