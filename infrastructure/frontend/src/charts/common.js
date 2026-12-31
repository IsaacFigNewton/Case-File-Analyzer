// Shared chart plumbing: Plotly layout defaults, bar sizing, tick thinning, label safety.
// Figure builders are pure: (data, theme) -> {traces, layout}; PlotlyChart draws them.
//
// Mark specs (from the dataviz guidance): bars at most 24px thick with 4px rounded
// data ends, hairline solid gridlines, markers >= 8px with a 2px surface ring,
// one color for a single series, text in text colors (never the series color).

export const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const MAX_BAR_PX = 24;

/** The current theme's colors, read from the CSS custom properties in styles.css. */
/**
 * Plotly reads a few HTML-like tags in text (<b>, <br>, <a href>). Labels here come
 * from case-file data, so escape them; Plotly turns the entities back into
 * literal characters.
 */
export function escapeText(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/** Shorten a label for an axis tick; the full text stays in the tooltip and table. */
export function truncate(label, max = 36) {
  const text = String(label);
  return text.length <= max ? text : `${text.slice(0, max - 1).trimEnd()}…`;
}

export function axis(theme, overrides = {}) {
  return {
    gridcolor: theme.grid,
    gridwidth: 1,
    linecolor: theme.baseline,
    zerolinecolor: theme.baseline,
    zerolinewidth: 1,
    tickfont: { color: theme.muted, size: 12 },
    title: { font: { color: theme.muted, size: 12 } },
    automargin: true,
    fixedrange: true,
    ...overrides,
  };
}

export function baseLayout(theme, overrides = {}) {
  return {
    paper_bgcolor: theme.surface,
    plot_bgcolor: theme.surface,
    font: { family: theme.font, size: 12, color: theme.muted },
    margin: { l: 8, r: 24, t: 8, b: 8 },
    hoverlabel: {
      bgcolor: theme.surface,
      bordercolor: theme.grid,
      font: { family: theme.font, color: theme.text, size: 13 },
      align: "left",
    },
    hovermode: "closest",
    showlegend: false,
    barcornerradius: 4,
    xaxis: axis(theme),
    yaxis: axis(theme),
    ...overrides,
  };
}

/** Integer ticks for count axes with small maxima (avoids 0, 0.2, 0.4 … on a count). */
export function countAxisTicks(maxValue) {
  return maxValue <= 10 ? { dtick: 1, tickformat: ",d" } : { tickformat: ",d" };
}

/**
 * Bar width in data units that keeps a column at most MAX_BAR_PX wide (and at most
 * `fill` of its bin) on an axis spanning `spanUnits` over `plotPx` pixels. Used for
 * histograms, where one or two bins would otherwise stretch across the plot.
 */
export function barWidthUnits(spanUnits, plotPx, binSize = 1, fill = 0.8) {
  if (!(spanUnits > 0) || !(plotPx > 0)) return binSize * fill;
  return Math.min(binSize * fill, (MAX_BAR_PX * spanUnits) / plotPx);
}

/** Tick values and labels thinned to at most ~7 labels. */
export function thinTicks(values, labels, maxLabels = 7) {
  const every = Math.max(1, Math.ceil(values.length / maxLabels));
  return {
    tickvals: values.filter((_, i) => i % every === 0),
    ticktext: labels.filter((_, i) => i % every === 0),
    tickangle: 0,
  };
}

export const PLOT_CONFIG = { displaylogo: false, responsive: true, displayModeBar: false };
