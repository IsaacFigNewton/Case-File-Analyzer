import { DataTable } from "../components/DataTable.jsx";
import { StatusBadge } from "../components/StatusBadge.jsx";
import { Button, Card } from "../components/ui.jsx";
import { ROUTES, countTiles, failureList, runMeta, summaryRows } from "../lib/runSummary.js";
import { useRun } from "./useRun.js";

const BUTTON_TEXT = { loading: "Loading…", starting: "Starting…", following: "Running…" };

/** The card for one background job: its button, last run, summary and counts. */
export function RunPanel({ route, enabled = true, pollIntervalMs }) {
  const { title, description } = ROUTES[route];
  const { run, phase, error, connectionNote, start } = useRun(route, { enabled, pollIntervalMs });
  const busy = phase !== "idle";
  const rows = summaryRows(route, run?.summary);
  const failures = failureList(route, run?.summary);
  const counts = countTiles(route, run?.counts);
  const meta = runMeta(run);

  return (
    <Card title={title} titleAs="h2" titleId={`${route}-title`} subtitle={description}>
      <div className="mt-4 mb-3.5">
        <Button onClick={start} disabled={!enabled || busy}>
          {BUTTON_TEXT[phase] || title}
        </Button>
      </div>

      <div aria-live="polite" aria-busy={busy}>
        {run && <StatusBadge status={run.status} />}
        {meta && <p className="mt-2 text-[13px] text-muted">{meta}</p>}
        {run?.error && <p className="mt-2 text-danger [overflow-wrap:anywhere]">{run.error}</p>}
        {error && <p className="mt-2 text-danger [overflow-wrap:anywhere]">{error}</p>}
        {connectionNote && <p className="mt-1.5 text-[13px] text-muted">{connectionNote}</p>}

        {rows.length > 0 && (
          <dl className="mt-3.5 grid grid-cols-[max-content_1fr] gap-x-[18px] gap-y-1">
            {rows.map((r) => (
              <div key={r.key} className="contents">
                <dt className="text-muted">{r.label}</dt>
                <dd className="tabular-nums">{r.value}</dd>
              </div>
            ))}
          </dl>
        )}

        {failures && (
          <details className="mt-3">
            <summary className="w-fit cursor-pointer text-[13px] text-muted">{failures.title}</summary>
            <DataTable
              columns={[{ key: "casefile_id", label: "Case file" }, { key: "error", label: "Error" }]}
              rows={failures.rows}
            />
          </details>
        )}

        {counts.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-7 border-t border-grid pt-3.5">
            {counts.map((c) => (
              <div key={c.key}>
                <div className="text-[22px] font-semibold tabular-nums">{c.value}</div>
                <div className="text-[13px] text-muted">{c.label}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </Card>
  );
}
