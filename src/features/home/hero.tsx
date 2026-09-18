import Link from "next/link";
import { Badge } from "@/components/ui";
import { HelixFigure } from "./helix";

export function Hero() {
  return (
    <section className="relative pb-4 pt-2 sm:pt-6">
      {/* Full-bleed scientific field behind the hero. Decorative only. */}
      <div
        aria-hidden
        className="field-grid pointer-events-none absolute -top-10 bottom-0 left-1/2 -z-10 w-screen -translate-x-1/2 sm:-top-14"
      />

      <div className="grid items-center gap-10 lg:grid-cols-[minmax(0,1fr)_320px] lg:gap-12">
        <div className="min-w-0">
          <Badge tone="indian">Population-aware genomics</Badge>

          <h1 className="mt-5 max-w-3xl text-[2.1rem] font-semibold leading-[1.06] tracking-tight sm:text-5xl lg:text-[3.4rem]">
            Genomic reference data does not represent India equally.
            <span className="mt-2 block text-muted">
              BharatGenome makes that gap visible, and usable.
            </span>
          </h1>

          <p className="mt-6 max-w-2xl text-[17px] leading-relaxed text-muted">
            Search a gene, variant, or rsID. BharatGenome puts Indian population
            evidence side by side with global reference evidence, explains the
            difference in plain language, and shows you exactly where each
            number came from and how far it can be trusted.
          </p>

          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              href="/explore"
              className="rounded-lg bg-accent px-5 py-2.5 text-sm font-semibold text-white transition-opacity hover:opacity-90 focus-visible:opacity-90"
            >
              Explore a gene or variant
            </Link>
            <Link
              href="/learn-genomics"
              className="rounded-lg border border-border bg-surface px-5 py-2.5 text-sm font-semibold transition-colors hover:border-accent/40 hover:text-accent"
            >
              New to genomics? Start here
            </Link>
          </div>

          <p className="mt-6 max-w-xl text-sm leading-relaxed text-muted">
            India has over 1.4 billion people. The reference resources modern
            genomics leans on were historically built from a limited set of
            populations — and allele frequencies differ between populations.
          </p>
        </div>

        <div className="relative mx-auto w-full max-w-[260px] lg:max-w-none">
          <HelixFigure />
        </div>
      </div>
    </section>
  );
}
