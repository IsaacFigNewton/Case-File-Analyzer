// The chart cards on the analytics page. Each has a Plotly chart (or an HTML figure)
// and a table view with the same numbers, so no value depends on hovering.

import { useCallback } from "react";
import { TableView } from "../components/DataTable.jsx";
import { PlotlyChart } from "../components/PlotlyChart.jsx";
import { Card, Empty } from "../components/ui.jsx";
import { rankedBarFigure, rankedEntries } from "../charts/categoricalBars.js";
import { COMPONENT_SPECS, histogramFigure, histogramRows } from "../charts/histograms.js";
import { columnTypeParts, describePart, statTiles } from "../charts/overview.js";
import { pcaFigure } from "../charts/pca.js";
import { SPIRAL_SPECS, angularFigure, cycleRows, timelineBins, timelineFigure } from "../charts/spiral.js";
import { formatNumber } from "../lib/format.js";

const capitalize = (s) => s.charAt(0).toUpperCase() + s.slice(1);

// ---------------------------------------------------------------- overview

export function StatTiles({ payload }) {
  return (
    <div className="grid grid-cols-[repeat(auto-fit,minmax(170px,1fr))] gap-4">
      {statTiles(payload).map((t) => (
        <div key={t.label} className="rounded-xl border border-line bg-surface px-[22px] py-5">
          <div className="text-[13px] text-muted">{t.label}</div>
          <div className="text-[28px] font-semibold tabular-nums">{t.value}</div>
          {t.detail && <div className="text-[13px] text-muted">{t.detail}</div>}
        </div>
      ))}
    </div>
  );
}

// Tailwind only generates classes it can see in the source, so spell them out.
const SLOT_BG = { 1: "bg-series-1", 2: "bg-series-2", 3: "bg-series-3", 4: "bg-series-4" };

export function ColumnTypesCard({ columnTypes }) {
  const parts = columnTypeParts(columnTypes);
  return (
    <Card
      title="Column types"
      subtitle="What kind of value each vectorized column holds. Nested columns aren't flattened into numbers yet."
    >
      <div role="img" aria-label={`Column types. ${parts.map(describePart).join(", ")}`} className="my-3.5 flex h-2 gap-0.5">
        {parts.filter((p) => p.value > 0).map((p) => (
          <div key={p.key} title={describePart(p)} className={`min-w-0.5 rounded ${SLOT_BG[p.slot]}`} style={{ flexGrow: p.value }} />
        ))}
      </div>
      <div className="flex flex-wrap gap-x-[18px] gap-y-1.5 text-[13px] text-muted">
        {parts.map((p) => (
          <span key={p.key}>
            <span aria-hidden="true" className={`mr-1.5 inline-block size-2.5 rounded-[3px] align-[-1px] ${SLOT_BG[p.slot]}`} />
            {p.label}
            <strong className="ml-1 font-semibold text-ink">{formatNumber(p.value)}</strong>
          </span>
        ))}
      </div>
    </Card>
  );
}

// ---------------------------------------------------------------- ranked bars

/** A ranked-bar card for a label -> count map. */
export function BarCard({ title, subtitle, counts, emptyText = "No values in this run.", unit = "case files", keepLast = null }) {
  const build = useCallback((theme) => rankedBarFigure(counts, theme, { keepLast, unit }), [counts, keepLast, unit]);
  const entries = rankedEntries(counts, { keepLast });
  if (entries.length === 0) {
    return <Card title={title} subtitle={subtitle}><Empty>{emptyText}</Empty></Card>;
  }
  const total = entries.reduce((sum, e) => sum + e.value, 0);
  return (
    <Card title={title} subtitle={subtitle}>
      <PlotlyChart build={build} label={`${title}: bar chart of ${entries.length} values`} />
      <TableView
        columns={[
          { key: "label", label: "Value" },
          { key: "value", label: capitalize(unit), numeric: true },
          { key: "share", label: "Share", numeric: true },
        ]}
        rows={entries.map((e) => ({ ...e, share: total ? `${((e.value / total) * 100).toFixed(1)}%` : "—" }))}
      />
    </Card>
  );
}

// ---------------------------------------------------------------- histograms

function Histogram({ values, spec, unit }) {
  const build = useCallback(
    (theme, width) => histogramFigure(values, theme, spec, { plotWidthPx: width - 40, unit }),
    [values, spec, unit],
  );
  return <PlotlyChart build={build} label={`${spec.title}: histogram`} />;
}

/** Small-multiple histograms, one per key in `series`. */
export function HistogramCard({ title, subtitle, series, unit }) {
  const keys = Object.keys(series || {});
  if (keys.length === 0) {
    return <Card title={title} subtitle={subtitle}><Empty>No values in this run.</Empty></Card>;
  }
  const tableRows = [];
  const multiples = keys.map((key) => {
    const spec = COMPONENT_SPECS[key] || { title: key };
    const rows = histogramRows(series[key], spec);
    rows.forEach((r) => tableRows.push({ measure: spec.title, ...r }));
    return (
      <div key={key}>
        <h4 className="mt-1.5 text-[13px] font-semibold text-muted">{spec.title}</h4>
        {rows.length ? <Histogram values={series[key]} spec={spec} unit={unit} /> : <Empty>No values.</Empty>}
      </div>
    );
  });
  return (
    <Card title={title} subtitle={subtitle}>
      <div className="grid grid-cols-[repeat(auto-fit,minmax(220px,1fr))] gap-x-5 gap-y-2">{multiples}</div>
      <TableView
        columns={[
          { key: "measure", label: "Measure" },
          { key: "value", label: "Value" },
          { key: "count", label: "Count", numeric: true },
        ]}
        rows={tableRows}
      />
    </Card>
  );
}

// ---------------------------------------------------------------- dates and times

export function TimelineCard({ spiral }) {
  const title = "Dates by month";
  const subtitle = "Start and end dates together, month by month across the whole period.";
  const build = useCallback((theme, width) => timelineFigure(spiral, theme, { plotWidthPx: width - 40 }), [spiral]);
  const binned = timelineBins(spiral);
  if (!binned) return <Card title={title} subtitle={subtitle}><Empty>No dates in this run.</Empty></Card>;
  return (
    <Card title={title} subtitle={subtitle}>
      <PlotlyChart build={build} label={`${title}: histogram`} />
      <TableView
        columns={[{ key: "month", label: "Month" }, { key: "count", label: "Dates", numeric: true }]}
        rows={binned.bins.map((_, i) => ({ month: binned.labels[i], count: binned.counts[i] })).filter((r) => r.count)}
      />
    </Card>
  );
}

const CYCLE_TEXT = {
  dates: {
    title: "Dates on the yearly cycle",
    subtitle: "Each date's position in the year (one turn = one year; months taken as 30.44 days, so positions are approximate).",
    column: "Date (approx.)",
  },
  times: {
    title: "Times on the daily cycle",
    subtitle: "Each time's position in the day (one turn = 24 hours).",
    column: "Time",
  },
};

export function CycleCard({ kind, spiral }) {
  const { title, subtitle, column } = CYCLE_TEXT[kind];
  const build = useCallback((theme) => angularFigure(spiral, theme, kind), [spiral, kind]);
  const rows = cycleRows(spiral, kind);
  if (rows.length === 0 || !SPIRAL_SPECS[kind]) {
    return <Card title={title} subtitle={subtitle}><Empty>No values in this run.</Empty></Card>;
  }
  return (
    <Card title={title} subtitle={subtitle}>
      <PlotlyChart build={build} label={`${title}: ${rows.length} points on a circle`} />
      <TableView columns={[{ key: "kind", label: "Point" }, { key: "position", label: column }]} rows={rows} />
    </Card>
  );
}

// ---------------------------------------------------------------- similarity

export function PcaCard({ pca }) {
  const title = "Case files by similarity (PCA)";
  const used = pca?.n_features_used;
  const subtitle =
    `Each point is a case file, placed by the first two principal components of its ${used ? `${formatNumber(used)} ` : ""}` +
    "standardized numeric features. Nearby points have similar features. Shape and color show who the crime was against.";
  const build = useCallback((theme) => pcaFigure(pca, theme), [pca]);
  const points = pca?.points || [];
  if (points.length === 0) {
    return <Card title={title} subtitle={subtitle}><Empty>{pca?.note || "Not enough case files for a projection."}</Empty></Card>;
  }
  return (
    <Card title={title} subtitle={subtitle}>
      <PlotlyChart build={build} label={`${title}: scatter of ${points.length} case files`} />
      <TableView
        columns={[
          { key: "casefile_id", label: "Case file" },
          { key: "crime_against", label: "Crime against" },
          { key: "pc1", label: "PC1", numeric: true },
          { key: "pc2", label: "PC2", numeric: true },
        ]}
        rows={points}
      />
    </Card>
  );
}

