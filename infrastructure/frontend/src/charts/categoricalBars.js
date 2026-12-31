// Ranked horizontal bars for label -> count maps: crime against, offense types,
// location city / landmark / environment, evidence collected, suspect force.
// One series, so one color and no legend; the value sits at each bar's tip.

import { axis, baseLayout, countAxisTicks, escapeText, truncate } from "./common.js";

const ROW_PX = 30;

/** [{label, value}] sorted by value (descending, then label), with `keepLast` moved to the end. */
export function rankedEntries(counts, { keepLast = null } = {}) {
  const entries = Object.entries(counts || {})
    .filter(([, value]) => typeof value === "number" && Number.isFinite(value))
    .map(([label, value]) => ({ label, value }))
    .sort((a, b) => b.value - a.value || a.label.localeCompare(b.label));
  if (keepLast !== null) {
    const index = entries.findIndex((e) => e.label === keepLast);
    if (index >= 0) entries.push(...entries.splice(index, 1));
  }
  return entries;
}

/** Plotly figure for a ranked bar chart, or null when there is nothing to draw. */
export function rankedBarFigure(counts, theme, { keepLast = null, unit = "case files" } = {}) {
  const entries = rankedEntries(counts, { keepLast });
  if (entries.length === 0) return null;
  const labels = entries.map((e) => escapeText(e.label));
  const values = entries.map((e) => e.value);
  const max = Math.max(...values, 1);
  const total = values.reduce((a, b) => a + b, 0);
  const shares = values.map((v) => (total ? `${((v / total) * 100).toFixed(1)}% of ${total.toLocaleString()}` : ""));

  const trace = {
    type: "bar",
    orientation: "h",
    x: values,
    y: labels,
    marker: { color: theme.series[0] },
    text: values.map((v) => v.toLocaleString()),
    textposition: "outside",
    cliponaxis: false,
    textfont: { color: theme.muted, size: 12 },
    customdata: labels.map((label, i) => [label, shares[i]]),
    hovertemplate: `<b>%{x:,}</b> ${unit}<br>%{customdata[0]}<br>%{customdata[1]}<extra></extra>`,
  };
  const height = entries.length * ROW_PX + 60;
  const layout = baseLayout(theme, {
    height,
    bargap: 0.3,
    margin: { l: 8, r: 36, t: 4, b: 8 },
    xaxis: axis(theme, { rangemode: "tozero", range: [0, max * 1.12], ...countAxisTicks(max) }),
    yaxis: axis(theme, {
      autorange: "reversed",
      showgrid: false,
      tickvals: labels,
      ticktext: entries.map((e) => escapeText(truncate(e.label))),
      ticks: "",
      ticklabelstandoff: 6,
      linecolor: theme.baseline,
    }),
  });
  return { traces: [trace], layout, entries };
}

