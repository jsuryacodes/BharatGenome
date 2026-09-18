import Link from "next/link";

const NAV = [
  { href: "/", label: "Home" },
  { href: "/explore", label: "Explore" },
  { href: "/learn-genomics", label: "Learn Genomics" },
  { href: "/methodology", label: "Methodology" },
];

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-20 border-b border-border bg-bg/85 backdrop-blur">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
        <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight">
          <span
            aria-hidden
            className="h-5 w-5 rounded-full border-2 border-accent"
            style={{
              background:
                "conic-gradient(var(--accent) 0 40%, var(--global) 40% 100%)",
            }}
          />
          BharatGenome
        </Link>
        <nav className="flex flex-wrap items-center gap-x-5 gap-y-1 text-sm">
          {NAV.slice(1).map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="text-muted transition-colors hover:text-fg"
            >
              {item.label}
            </Link>
          ))}
        </nav>
        <span className="ml-auto hidden rounded-full border border-border px-2.5 py-0.5 text-xs text-muted sm:inline">
          Research prototype
        </span>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="mt-20 border-t border-border">
      <div className="mx-auto max-w-6xl px-4 py-8 text-sm text-muted">
        <p className="max-w-2xl leading-relaxed">
          BharatGenome is a research and educational prototype for comparing
          Indian and global genomic evidence. It is not a clinical tool and does
          not provide diagnosis, treatment advice, disease prediction, or
          clinical decision support.
        </p>
        <div className="mt-4 flex flex-wrap gap-x-5 gap-y-1">
          {NAV.map((item) => (
            <Link key={item.href} href={item.href} className="hover:text-fg">
              {item.label}
            </Link>
          ))}
          <a
            href="https://github.com/jsuryacodes/BharatGenome"
            className="hover:text-fg"
          >
            Source
          </a>
        </div>
      </div>
    </footer>
  );
}
