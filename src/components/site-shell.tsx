import Link from "next/link";
import { MobileNav, ScrollProgress } from "./site-nav";

export const NAV = [
  { href: "/", label: "Home" },
  { href: "/explore", label: "Explore" },
  { href: "/learn-genomics", label: "Learn Genomics" },
  { href: "/methodology", label: "Methodology" },
];

export function BrandMark({ size = 20 }: { size?: number }) {
  return (
    <span
      aria-hidden
      className="relative inline-flex shrink-0 items-center justify-center rounded-full"
      style={{ width: size, height: size }}
    >
      <svg viewBox="0 0 24 24" width={size} height={size} fill="none">
        <circle cx="12" cy="12" r="10.5" stroke="var(--border)" />
        <path
          d="M7 2.5c0 4.5 10 4.5 10 9.5s-10 5-10 9.5"
          stroke="var(--accent)"
          strokeWidth="1.6"
          strokeLinecap="round"
        />
        <path
          d="M17 2.5c0 4.5-10 4.5-10 9.5s10 5 10 9.5"
          stroke="var(--global)"
          strokeWidth="1.6"
          strokeLinecap="round"
        />
      </svg>
    </span>
  );
}

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-40 border-b border-border bg-bg/80 backdrop-blur-md">
      <ScrollProgress />
      <div className="mx-auto flex max-w-6xl items-center gap-4 px-4 py-3">
        <Link
          href="/"
          className="flex items-center gap-2 font-semibold tracking-tight"
        >
          <BrandMark />
          <span>
            Bharat<span className="text-accent">Genome</span>
          </span>
        </Link>

        <nav
          aria-label="Primary"
          className="ml-4 hidden items-center gap-1 text-sm md:flex"
        >
          {NAV.slice(1).map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="rounded-lg px-3 py-1.5 text-muted transition-colors hover:bg-surface hover:text-fg"
            >
              {item.label}
            </Link>
          ))}
        </nav>

        <div className="ml-auto flex items-center gap-3">
          <span className="hidden items-center gap-1.5 rounded-full border border-border px-2.5 py-1 text-xs text-muted lg:inline-flex">
            <span
              aria-hidden
              className="anim-pulse-soft h-1.5 w-1.5 rounded-full bg-accent"
            />
            Research prototype
          </span>
          <Link
            href="/explore"
            className="hidden rounded-lg bg-accent px-3.5 py-1.5 text-sm font-semibold text-white transition-opacity hover:opacity-90 sm:inline-block"
          >
            Explore
          </Link>
          <MobileNav items={NAV} />
        </div>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="mt-24 border-t border-border bg-bg-deep">
      <div className="mx-auto max-w-6xl px-4 py-12">
        <div className="grid gap-8 sm:grid-cols-2">
          <div>
            <Link href="/" className="flex items-center gap-2 font-semibold">
              <BrandMark size={18} />
              BharatGenome
            </Link>
            <p className="mt-3 max-w-md text-sm leading-relaxed text-muted">
              A research and educational prototype for comparing Indian and
              global genomic evidence. It is not a clinical tool and does not
              provide diagnosis, treatment advice, disease prediction, or
              clinical decision support.
            </p>
          </div>
          <div className="sm:justify-self-end">
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-muted">
              Navigate
            </p>
            <ul className="mt-3 space-y-2 text-sm">
              {NAV.map((item) => (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    className="text-muted transition-colors hover:text-fg"
                  >
                    {item.label}
                  </Link>
                </li>
              ))}
              <li>
                <a
                  href="https://github.com/jsuryacodes/BharatGenome"
                  className="text-muted transition-colors hover:text-fg"
                >
                  Source
                </a>
              </li>
            </ul>
          </div>
        </div>
        <p className="mt-10 border-t border-border pt-6 text-xs text-muted">
          No genomic datasets are bundled in this repository and no scientific
          results are invented. Conceptual visuals are labelled as such.
        </p>
      </div>
    </footer>
  );
}
