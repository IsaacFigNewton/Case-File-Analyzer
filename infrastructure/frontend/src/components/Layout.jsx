const PAGES = [
  { key: "pipeline", href: "index.html", label: "Pipeline" },
  { key: "analytics", href: "analytics.html", label: "Analytics" },
];

/** Page frame: header with navigation, then the page title, lede and content. */
export function Layout({ page, title, lede, children }) {
  return (
    <>
      <header className="flex items-center gap-6 border-b border-line bg-surface px-8 py-3.5 max-sm:px-4">
        <span className="text-base font-semibold">Case File Analyzer</span>
        <nav aria-label="Pages" className="flex gap-1">
          {PAGES.map((p) => (
            <a
              key={p.key}
              href={p.href}
              aria-current={p.key === page ? "page" : undefined}
              className="rounded-md px-3 py-1.5 text-muted no-underline hover:bg-surface-2 hover:text-ink aria-[current=page]:bg-surface-2 aria-[current=page]:font-semibold aria-[current=page]:text-ink"
            >
              {p.label}
            </a>
          ))}
        </nav>
      </header>
      <main className="mx-auto max-w-[1200px] px-8 pt-7 pb-16 max-sm:px-4 max-sm:pt-5">
        <h1 className="mb-1 text-[22px] font-semibold">{title}</h1>
        {lede && <p className="mb-6 max-w-[70ch] text-muted">{lede}</p>}
        {children}
      </main>
    </>
  );
}
