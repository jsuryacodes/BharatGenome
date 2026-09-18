import { Reveal } from "@/components/reveal";
import { Badge, SectionHeading } from "@/components/ui";

const JOURNEY = [
  { step: "Search", body: "a gene symbol, a variant, or an rsID" },
  { step: "Compare", body: "Indian population evidence against global reference evidence" },
  { step: "Understand", body: "what the difference means, in plain language" },
  { step: "Check", body: "supporting literature and where every number came from" },
  { step: "Judge", body: "confidence, coverage gaps, and stated limitations" },
];

const FLOW = [
  { node: "Query", body: "gene, variant, or rsID" },
  { node: "Provider adapters", body: "one contract per external source" },
  { node: "Comparison layer", body: "Indian vs global, on one scale" },
  { node: "Provenance + confidence", body: "source, version, and coverage attached" },
  { node: "Interpretation", body: "plain-language reading, with its limits" },
];

export function HowItWorks() {
  return (
    <section className="space-y-8">
      <Reveal>
        <SectionHeading
          eyebrow="How it works"
          title="A research workflow, not a fact sheet"
          lead="BharatGenome is a population-aware genomic research interface. It compares Indian and broader global genomic evidence and reports representation differences with their provenance and limits attached."
        />
      </Reveal>

      {/* Five-step journey: horizontal rail on desktop, stacked on mobile. */}
      <Reveal delay={60}>
        <div className="relative">
          <div
            aria-hidden
            className="absolute left-[19px] top-4 bottom-4 w-px bg-border lg:left-0 lg:right-0 lg:top-[19px] lg:bottom-auto lg:h-px lg:w-auto"
          />
          <ol className="relative grid gap-4 lg:grid-cols-5 lg:gap-3">
            {JOURNEY.map((j, i) => (
              <li key={j.step} className="group flex gap-4 lg:block">
                <span
                  aria-hidden
                  className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-border bg-surface font-mono text-xs text-muted transition-colors group-hover:border-accent group-hover:bg-accent group-hover:text-white"
                >
                  {String(i + 1).padStart(2, "0")}
                </span>
                <div className="min-w-0 lg:mt-4">
                  <p className="font-semibold tracking-tight">{j.step}</p>
                  <p className="mt-1 text-sm leading-relaxed text-muted">
                    {j.body}
                  </p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </Reveal>

      {/* Conceptual architecture. */}
      <Reveal delay={100}>
        <figure className="rounded-xl border border-dashed border-border bg-surface p-5 sm:p-6">
          <figcaption className="mb-5 flex flex-wrap items-center gap-2">
            <Badge tone="warn">Conceptual architecture</Badge>
            <span className="text-xs text-muted">
              How a request flows through the product. No provider is connected
              in this build.
            </span>
          </figcaption>

          <ol className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {FLOW.map((f, i) => (
              <li key={f.node} className="relative min-w-0">
                <div className="lift h-full rounded-lg border border-border bg-bg p-4">
                  <p className="font-mono text-[11px] uppercase tracking-wide text-accent">
                    {String(i + 1).padStart(2, "0")}
                  </p>
                  <p className="mt-1 text-sm font-semibold">{f.node}</p>
                  <p className="mt-1 text-xs leading-relaxed text-muted">
                    {f.body}
                  </p>
                </div>
                {i < FLOW.length - 1 && (
                  <span
                    aria-hidden
                    className="pointer-events-none absolute -bottom-3 left-1/2 -translate-x-1/2 text-muted lg:-right-3 lg:bottom-auto lg:left-auto lg:top-1/2 lg:-translate-y-1/2 lg:translate-x-0"
                  >
                    <svg
                      viewBox="0 0 12 12"
                      className="h-3 w-3 rotate-90 lg:rotate-0"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.5"
                    >
                      <path d="M1 6h9M6.5 2.5L10 6l-3.5 3.5" />
                    </svg>
                  </span>
                )}
              </li>
            ))}
          </ol>
        </figure>
      </Reveal>
    </section>
  );
}
