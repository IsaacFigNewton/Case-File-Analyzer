// The spiral (cyclic) encodings of dates and times.
//
// The pipeline turns each date into linear_t = month*30.44 + day + year*365.25 days
// (one turn = one year) and each time into linear_t = hour*60 + minute (one turn =
// one day), then stores cos/sin of the angle. The angular chart puts each start and
// end on the unit circle; for dates, a month-by-month timeline of linear_t shows
// when the incidents happened across years.

import { MONTHS, axis, barWidthUnits, baseLayout, countAxisTicks, thinTicks } from "./common.js";

const TAU = 2 * Math.PI;
const DAYS_PER_CYCLE = 365.25;
const DAYS_PER_MONTH = 30.44;
const MINUTES_PER_DAY = 1440;

export const SPIRAL_SPECS = {
  dates: {
    // the angle where each quarter's first day sits
    ticks: [1, 4, 7, 10].map((m) => ({ label: MONTHS[m - 1], angle: (TAU * (m * DAYS_PER_MONTH + 1)) / DAYS_PER_CYCLE })),
    describe: (angle) => {
      const position = ((angle / TAU) * DAYS_PER_CYCLE + DAYS_PER_CYCLE) % DAYS_PER_CYCLE;
      let month = Math.floor(position / DAYS_PER_MONTH);
      let day = Math.round(position - month * DAYS_PER_MONTH);
      if (month < 1) { month = 12; day = Math.max(1, day); }
      return `≈ ${MONTHS[Math.min(month, 12) - 1]} ${Math.max(1, day)}`;
    },
  },
  times: {
    ticks: [0, 6, 12, 18].map((h) => ({ label: `${String(h).padStart(2, "0")}:00`, angle: (TAU * h * 60) / MINUTES_PER_DAY })),
    describe: (angle) => {
      const minutes = Math.round(((angle / TAU) * MINUTES_PER_DAY + MINUTES_PER_DAY) % MINUTES_PER_DAY) % MINUTES_PER_DAY;
      return `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
    },
  },
};

function points(side) {
  const xs = (side && side.x) || [];
  const ys = (side && side.y) || [];
  const out = [];
  for (let i = 0; i < Math.min(xs.length, ys.length); i++) {
    if (Number.isFinite(xs[i]) && Number.isFinite(ys[i])) out.push([xs[i], ys[i]]);
  }
  return out;
}

/** Finite start and end points on the unit circle: {start: [[x, y]], end: [[x, y]]}. */
export function cyclePoints(spiral) {
  return { start: points(spiral && spiral.start), end: points(spiral && spiral.end) };
}

/** Table rows: [{kind: "Start" | "End", position}] with each position described. */
export function cycleRows(spiral, kind) {
  const { describe } = SPIRAL_SPECS[kind];
  const { start, end } = cyclePoints(spiral);
  const row = (label) => (p) => ({ kind: label, position: describe(Math.atan2(p[1], p[0])) });
  return [...start.map(row("Start")), ...end.map(row("End"))];
}

/** Angular chart: start (filled circle) and end (diamond) on the unit circle, or null. */
export function angularFigure(spiral, theme, kind) {
  const spec = SPIRAL_SPECS[kind];
  const { start, end } = cyclePoints(spiral);
  if (start.length + end.length === 0) return null;

  const trace = (pts, name, color, symbol, size) => ({
    type: "scatter",
    mode: "markers",
    name,
    x: pts.map((p) => p[0]),
    y: pts.map((p) => p[1]),
    customdata: pts.map((p) => spec.describe(Math.atan2(p[1], p[0]))),
    marker: symbol.endsWith("-open")
      ? { color, symbol, size, line: { color, width: 2 } }
      : { color, symbol, size, line: { color: theme.surface, width: 2 } },
    hovertemplate: `<b>%{customdata}</b><br>${name}<extra></extra>`,
  });
  const traces = [
    trace(start, kind === "dates" ? "Start date" : "Start time", theme.series[0], "circle", 10),
    // an open diamond on top, so an end at the same spot as its start leaves both visible
    trace(end, kind === "dates" ? "End date" : "End time", theme.series[1], "diamond-open", 16),
  ].filter((t) => t.x.length);

  const layout = baseLayout(theme, {
    height: 320,
    showlegend: traces.length > 1,
    legend: { orientation: "h", x: 0, y: -0.02, yanchor: "top", font: { color: theme.muted }, traceorder: "normal" },
    margin: { l: 8, r: 8, t: 8, b: 8 },
    xaxis: axis(theme, { visible: false, range: [-1.38, 1.38] }),
    yaxis: axis(theme, { visible: false, range: [-1.38, 1.38], scaleanchor: "x", scaleratio: 1 }),
    shapes: [
      { type: "circle", xref: "x", yref: "y", x0: -1, y0: -1, x1: 1, y1: 1, line: { color: theme.baseline, width: 1 }, layer: "below" },
      ...spec.ticks.map((t) => ({
        type: "line", xref: "x", yref: "y", layer: "below",
        x0: 0.94 * Math.cos(t.angle), y0: 0.94 * Math.sin(t.angle),
        x1: 1.06 * Math.cos(t.angle), y1: 1.06 * Math.sin(t.angle),
        line: { color: theme.baseline, width: 1 },
      })),
    ],
    annotations: spec.ticks.map((t) => ({
      x: 1.2 * Math.cos(t.angle), y: 1.2 * Math.sin(t.angle), xref: "x", yref: "y",
      text: t.label, showarrow: false, font: { color: theme.muted, size: 12 },
    })),
  });
  return { traces, layout, start, end };
}

/** Month index (year*12 + month, approximately) for a date linear_t in days. */
export function monthIndex(linearDays) {
  return Math.floor(linearDays / (DAYS_PER_CYCLE / 12));
}

export function monthLabel(index) {
  const year = Math.floor(index / 12);
  const month = index % 12; // 0 means December of the previous year
  return month === 0 ? `Dec ${year - 1}` : `${MONTHS[month - 1]} ${year}`;
}

/** Month-by-month counts of date linear_t (start and end dates together), or null. */
export function timelineBins(spiral) {
  const values = ((spiral && spiral.linear_t) || []).filter((v) => typeof v === "number" && Number.isFinite(v));
  if (values.length === 0) return null;
  const indexes = values.map(monthIndex);
  const lo = Math.min(...indexes);
  const hi = Math.max(...indexes);
  const bins = [];
  for (let i = lo; i <= hi; i++) bins.push(i);
  const counts = bins.map((b) => indexes.filter((i) => i === b).length);
  return { bins, counts, labels: bins.map(monthLabel) };
}

/** Plotly figure for the month timeline, or null when there are no dates. */
export function timelineFigure(spiral, theme, { plotWidthPx = 600 } = {}) {
  const binned = timelineBins(spiral);
  if (!binned) return null;
  const { bins, counts, labels } = binned;
  const max = Math.max(...counts, 1);
  const range = [bins[0] - 0.5, bins[bins.length - 1] + 0.5];

  const trace = {
    type: "bar",
    x: bins,
    y: counts,
    width: barWidthUnits(range[1] - range[0], plotWidthPx),
    marker: { color: theme.series[0] },
    customdata: labels,
    hovertemplate: "<b>%{y:,}</b> dates<br>%{customdata}<extra></extra>",
  };
  const layout = baseLayout(theme, {
    height: 200,
    margin: { l: 8, r: 8, t: 4, b: 8 },
    xaxis: axis(theme, { type: "linear", showgrid: false, zeroline: false, ticks: "", ...thinTicks(bins, labels, 10), range }),
    yaxis: axis(theme, { rangemode: "tozero", range: [0, max * 1.1], ...countAxisTicks(max) }),
  });
  return { traces: [trace], layout };
}
