import Link from "next/link";
import { Reveal } from "@/components/reveal";
import { Callout, Card, SectionHeading } from "@/components/ui";
import { Hero } from "@/features/home/hero";
import { Story } from "@/features/home/story";
import { TheGap } from "@/features/home/gap";
import { HowItWorks } from "@/features/home/how-it-works";

const IMPACT = [
  {
    title: "Better-calibrated frequency baselines",
    body: "When a frequency is reported against the population it was measured in, common and rare stop being guesses borrowed from somewhere else.",
  },
  {
    title: "More relevant reference panels",
    body: "Analyses that lean on reference panels — imputation, filtering, association testing — depend on those panels resembling the people being studied.",
  },
  {
    title: "Research that transfers",
    body: "Stating which population a result came from, and how well covered that population is, is what lets the next study know whether the result applies to it.",
  },
];

export default function HomePage() {
  return (
    <div className="space-y-24 sm:space-y-28">
      <Hero />

      <Story />

      <TheGap />

      <HowItWorks />

      {/* Impact + scope */}
      <section className="space-y-6">
        <Reveal>
          <SectionHeading
            eyebrow="Why it matters"
            title="What better representation can enable"
            lead="All of this is about research quality, not clinical outcomes. BharatGenome makes no claim about any individual's health."
          />
        </Reveal>

        <Reveal delay={60}>
          <div className="grid gap-4 md:grid-cols-3">
            {IMPACT.map((item) => (
              <Card key={item.title} className="lift h-full">
                <h3 className="text-base font-semibold">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-muted">
                  {item.body}
                </p>
              </Card>
            ))}
          </div>
        </Reveal>

        <Reveal delay={100}>
          <div className="grid gap-4 md:grid-cols-2">
            <Card className="h-full">
              <h3 className="text-base font-semibold">What this is</h3>
              <ul className="mt-3 space-y-2 text-sm leading-relaxed text-muted">
                <li>A research and educational prototype.</li>
                <li>
                  A comparison layer over genomic providers, with provenance and
                  confidence reported alongside every result.
                </li>
                <li>
                  An explanation of why population representation changes what a
                  genomic finding means.
                </li>
              </ul>
            </Card>
            <Card className="h-full">
              <h3 className="text-base font-semibold">What this is not</h3>
              <ul className="mt-3 space-y-2 text-sm leading-relaxed text-muted">
                <li>Not a diagnostic or clinical decision support tool.</li>
                <li>Not a source of treatment advice or disease prediction.</li>
                <li>
                  Not a store of individual-level genetic data — BharatGenome
                  holds none.
                </li>
              </ul>
            </Card>
          </div>
        </Reveal>

        <Reveal delay={140}>
          <Callout title="Current status: provider integrations are not yet connected">
            This build ships the product, the comparison architecture, and the
            provider contracts. No genomic datasets are bundled in this
            repository and no scientific results are invented. Until a real
            provider is configured, Explore reports that plainly rather than
            showing a number it cannot stand behind. See{" "}
            <Link
              href="/methodology"
              className="font-medium text-fg underline underline-offset-2 hover:text-accent"
            >
              Methodology
            </Link>{" "}
            for exactly where real data will plug in.
          </Callout>
        </Reveal>

        <Reveal delay={180}>
          <div className="flex flex-wrap items-center gap-3 rounded-xl border border-border bg-bg-deep p-5">
            <p className="min-w-0 flex-1 text-sm leading-relaxed text-muted">
              Start with a gene or variant, or learn the ideas first.
            </p>
            <div className="flex flex-wrap gap-3">
              <Link
                href="/explore"
                className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-white transition-opacity hover:opacity-90"
              >
                Explore
              </Link>
              <Link
                href="/learn-genomics"
                className="rounded-lg border border-border bg-surface px-4 py-2 text-sm font-semibold transition-colors hover:border-accent/40 hover:text-accent"
              >
                Learn Genomics
              </Link>
            </div>
          </div>
        </Reveal>
      </section>
    </div>
  );
}
