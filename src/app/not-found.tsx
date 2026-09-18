import Link from "next/link";

export default function NotFound() {
  return (
    <div className="py-16 text-center">
      <p className="text-xs font-semibold uppercase tracking-[0.16em] text-accent">
        404
      </p>
      <h1 className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl">
        That page does not exist
      </h1>
      <p className="mx-auto mt-3 max-w-md text-sm leading-relaxed text-muted">
        The link may be out of date. Everything in BharatGenome is reachable
        from the three sections below.
      </p>
      <div className="mt-7 flex flex-wrap justify-center gap-3">
        <Link
          href="/explore"
          className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-white transition-opacity hover:opacity-90"
        >
          Explore
        </Link>
        <Link
          href="/learn-genomics"
          className="rounded-lg border border-border bg-surface px-4 py-2 text-sm font-semibold transition-colors hover:border-accent/40"
        >
          Learn Genomics
        </Link>
        <Link
          href="/methodology"
          className="rounded-lg border border-border bg-surface px-4 py-2 text-sm font-semibold transition-colors hover:border-accent/40"
        >
          Methodology
        </Link>
      </div>
    </div>
  );
}
