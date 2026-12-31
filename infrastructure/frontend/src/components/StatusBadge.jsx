import { STATUS_TEXT } from "../lib/runSummary.js";

// Status colors are reserved for state, and always come with an icon and a label.
const ICON_BG = {
  succeeded: "bg-good",
  failed: "bg-critical",
  timed_out: "bg-serious",
  running: "bg-accent animate-pulse motion-reduce:animate-none",
  queued: "bg-accent",
};

export function StatusBadge({ status }) {
  const text = STATUS_TEXT[status] || { label: status || "Unknown", icon: "?" };
  return (
    <span className="inline-flex items-center gap-[7px] font-semibold" data-status={status || "unknown"}>
      <span
        aria-hidden="true"
        className={`inline-grid size-[18px] place-items-center rounded-full text-[11px] leading-none text-white ${ICON_BG[status] || "bg-neutral"}`}
      >
        {text.icon}
      </span>
      <span>{text.label}</span>
    </span>
  );
}
