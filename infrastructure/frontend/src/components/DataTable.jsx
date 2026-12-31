import { formatCell } from "../lib/format.js";

/** A table with a header row; columns are [{key, label, numeric, format}]. */
export function DataTable({ columns, rows }) {
  const cell = (numeric) => `border-b border-grid px-2.5 py-1.5 align-top ${numeric ? "text-right tabular-nums" : "text-left"}`;
  return (
    <div className="mt-2 overflow-x-auto">
      <table className="w-full border-collapse text-[13px]">
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key} scope="col" className={`${cell(c.numeric)} font-semibold text-muted`}>{c.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {columns.map((c) => (
                <td key={c.key} className={cell(c.numeric)}>{formatCell(row[c.key], c)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** A collapsible table, so no value depends on hovering a chart. */
export function TableView({ columns, rows, summary = "Table" }) {
  return (
    <details className="mt-3">
      <summary className="w-fit cursor-pointer text-[13px] text-muted">{summary}</summary>
      <DataTable columns={columns} rows={rows} />
    </details>
  );
}
