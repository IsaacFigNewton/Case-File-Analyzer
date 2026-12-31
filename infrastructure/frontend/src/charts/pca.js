// 2-D PCA of the vectorized case files, colored by crime_against.
//
// Scatter plots put every pair of colors next to each other, and only the first
// three categorical slots stay distinguishable in all pairs (validated for both
// themes), so categories past the three most common fold into "Other". Each
// category also gets its own marker shape, so identity never rests on color alone.

import { axis, baseLayout, escapeText } from "./common.js";

export const MAX_NAMED_CATEGORIES = 3;
export const NOT_RECORDED = "Not recorded";
export const OTHER = "Other";
const SYMBOLS = ["circle", "square", "diamond"];

/** Group points into at most three named categories, plus "Other" and "Not recorded". */
export function groupPoints(points) {
  const valid = (points || []).filter((p) => Number.isFinite(p.pc1) && Number.isFinite(p.pc2));
  const counts = new Map();
  for (const p of valid) {
    if (p.crime_against === null || p.crime_against === undefined || p.crime_against === "") continue;
    const key = String(p.crime_against);
    counts.set(key, (counts.get(key) || 0) + 1);
  }
  const named = [...counts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, MAX_NAMED_CATEGORIES)
    .map(([key]) => key);

  const groups = new Map(named.map((name) => [name, []]));
  for (const p of valid) {
    const raw = p.crime_against === null || p.crime_against === undefined || p.crime_against === "" ? null : String(p.crime_against);
    const group = raw === null ? NOT_RECORDED : named.includes(raw) ? raw : OTHER;
    if (!groups.has(group)) groups.set(group, []);
    groups.get(group).push(p);
  }
  return [...groups.entries()].filter(([, pts]) => pts.length).map(([name, pts]) => ({ name, points: pts }));
}

function percent(value) {
  return Number.isFinite(value) ? `${(value * 100).toFixed(1)}%` : "?";
}

/** Plotly figure, or null when the payload has no points (see pca.note). */
export function pcaFigure(pca, theme) {
  const groups = groupPoints(pca && pca.points);
  if (groups.length === 0) return null;
  const ratio = (pca && pca.explained_variance_ratio) || [];

  let namedIndex = 0;
  const single = groups.length === 1; // one series: one color (slot 1), no legend
  const traces = groups.map(({ name, points }) => {
    const isNamed = single || (name !== OTHER && name !== NOT_RECORDED);
    const color = isNamed ? theme.series[namedIndex] : theme.other;
    const symbol = isNamed ? SYMBOLS[namedIndex] : name === OTHER ? "triangle-up" : "circle-open";
    if (isNamed) namedIndex += 1;
    return {
      type: "scatter",
      mode: "markers",
      name: escapeText(name),
      x: points.map((p) => p.pc1),
      y: points.map((p) => p.pc2),
      customdata: points.map((p) => [escapeText(p.casefile_id), escapeText(p.crime_against ?? NOT_RECORDED)]),
      marker: {
        color,
        symbol,
        size: 11,
        line: symbol === "circle-open" ? { color, width: 2 } : { color: theme.surface, width: 2 },
      },
      hovertemplate: "<b>%{customdata[0]}</b><br>Crime against: %{customdata[1]}<br>PC1 %{x:.2f} · PC2 %{y:.2f}<extra></extra>",
    };
  });

  const layout = baseLayout(theme, {
    height: 420,
    showlegend: traces.length > 1,
    legend: { orientation: "h", x: 0, y: 1.02, yanchor: "bottom", font: { color: theme.muted } },
    margin: { l: 8, r: 16, t: traces.length > 1 ? 32 : 8, b: 8 },
    hoverdistance: 24,
    xaxis: axis(theme, { title: { text: `PC1 · ${percent(ratio[0])} of variance`, font: { color: theme.muted, size: 12 } }, zeroline: true }),
    yaxis: axis(theme, { title: { text: `PC2 · ${percent(ratio[1])} of variance`, font: { color: theme.muted, size: 12 } }, zeroline: true }),
  });
  return { traces, layout, groups };
}
