// Small building blocks shared by both pages.

export function Button({ className = "", ...props }) {
  return (
    <button
      type="button"
      className={`min-w-[120px] cursor-pointer rounded-lg bg-accent px-[18px] py-[9px] font-semibold text-on-accent enabled:hover:bg-accent-hover disabled:cursor-default disabled:opacity-55 ${className}`}
      {...props}
    />
  );
}

/** A message bar: kind "error" (red edge, role=alert) or "info" (accent edge, role=status). */
export function Banner({ kind = "error", children }) {
  return (
    <div
      role={kind === "error" ? "alert" : "status"}
      className={`mb-5 rounded-lg border border-l-4 border-line bg-surface px-4 py-3 ${kind === "error" ? "border-l-critical" : "border-l-accent"}`}
    >
      {children}
    </div>
  );
}

export function Card({ title, titleAs: Title = "h3", titleId, subtitle, children, className = "" }) {
  return (
    <section className={`rounded-xl border border-line bg-surface px-[22px] py-5 ${className}`} aria-labelledby={titleId}>
      {title && <Title id={titleId} className={Title === "h2" ? "text-[17px] font-semibold" : "text-[15px] font-semibold"}>{title}</Title>}
      {subtitle && <p className="mt-0.5 mb-3 text-[13px] text-muted">{subtitle}</p>}
      {children}
    </section>
  );
}

export function Section({ title, lede, children }) {
  return (
    <section className="mt-8">
      <h2 className="mb-1 text-[17px] font-semibold">{title}</h2>
      {lede && <p className="mb-3.5 max-w-[70ch] text-sm text-muted">{lede}</p>}
      {children}
    </section>
  );
}

/** Cards side by side, as many columns as fit (each at least `min` px wide). */
export function Grid({ min = 340, className = "", children }) {
  return (
    <div className={`grid items-start gap-5 ${className}`} style={{ gridTemplateColumns: `repeat(auto-fit, minmax(min(${min}px, 100%), 1fr))` }}>
      {children}
    </div>
  );
}

export function Empty({ children }) {
  return <p className="py-[18px] text-sm text-muted">{children}</p>;
}
