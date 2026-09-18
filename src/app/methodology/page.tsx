import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";
import { Badge, Callout, Card, SectionHeading, Stat } from "@/components/ui";
import { Reveal } from "@/components/reveal";
import { PipelineDiagram } from "@/features/methodology/pipeline-diagram";
import { ProviderStatusTable } from "@/features/methodology/provider-status-table";

export const metadata: Metadata = {
  title: "Methodology",
  description:
    "What BharatGenome compares, how providers and literature are incorporated, and the limits of the current prototype.",
};

const STEPS = [
  {
    title: "Resolve the query",
    body: "A gene symbol, variant notation, or rsID is classified and passed to each configured provider for resolution into concrete coordinates and alleles. If nothing can resolve it, that is reported — no coordinate is guessed.",
  },
  {
    title: "Ask each population provider independently",
    body: "Indian-scope and global-scope providers are queried in parallel with the same resolved identity. Each returns its own allele frequencies, sample size, and dataset version, or an explicit reason it returned nothing.",
  },
  {
    title: "Compare only what both sides supplied",
    body: "The comparison engine computes per-allele differences and fold changes. If either side is missing, no comparison is produced at all — a one-sided frequency list is not a comparison and is never rendered as one.",
  },
  {
    title: "Assess confidence from what was reported",
    body: "Confidence is derived from data availability and the smaller cohort's sample size, and is reported as 'unknown' whenever the comparison could not run. Every confidence level ships with its rationale.",
  },
  {
    title: "Attach literature and provenance",
    body: "A literature provider is queried for the gene or variant with population context. Every source consulted is listed with whether it was configured and whether it answered.",
  },
];

const CONFIDENCE = [
  {
    level: "Unknown",
    tone: "warn" as const,
    body: "The comparison could not run — a provider was unconfigured, had no record, or errored. No difference is reported.",
  },
  {
    level: "Low",
    tone: "neutral" as const,
    body: "Both sides answered, but the smaller cohort is small enough that the observed difference is weakly supported.",
  },
  {
    level: "Moderate",
    tone: "neutral" as const,
    body: "Both sides answered with a cohort size that supports reading the direction of the difference, not its precise magnitude.",
  },
  {
    level: "High",
    tone: "indian" as const,
    body: "Both sides answered from substantial cohorts. Still an aggregate comparison, not evidence about any individual.",
  },
];

const OUT_OF_SCOPE = [
  "Diagnosis, risk prediction, carrier status, or any clinical decision support.",
  "Individual-level genotypes, uploads, or personal genetic data of any kind.",
  "Generated citations, abstracts, PMIDs, or summaries of papers not retrieved.",
  "Imputed, defaulted, or cross-population-borrowed allele frequencies.",
  "Sub-population resolution within India — results are aggregates, not cohort-level.",
  "Causal claims. A frequency difference between populations is an observation, not a mechanism.",
];

export default function MethodologyPage() {
  return (
    <div className="space-y-16">
      <SectionHeading
        eyebrow="Methodology"
        title="What BharatGenome compares, and what it refuses to claim"
        lead="This page is deliberately explicit about method and limits. A comparison tool is only useful if you can see where its numbers came from and where they stop being trustworthy."
      />

      <Reveal as="section" className="space-y-5">
        <SectionHeading
          title="What is being compared"
          lead="For one gene, variant, or rsID: allele frequencies observed in Indian population data against those in broader global reference data, plus the availability of data on each side."
        />
        <div className="grid gap-4 md:grid-cols-2">
          <Card className="h-full border-l-2 border-l-accent">
            <h3 className="text-base font-semibold">Population representation</h3>
            <p className="mt-2 text-sm leading-relaxed text-muted">
              Genomic reference resources are built from the populations that
              were sequenced. India&apos;s share of that data is small relative
              to its population and its genetic diversity. BharatGenome treats
              that imbalance as a measurable property of a result, surfaced
              alongside the result itself, rather than as background context.
            </p>
          </Card>
          <Card className="h-full border-l-2 border-l-global">
            <h3 className="text-base font-semibold">Indian vs global evidence</h3>
            <p className="mt-2 text-sm leading-relaxed text-muted">
              &quot;Indian&quot; here means aggregate evidence from Indian
              population cohorts; &quot;global&quot; means broad multi-population
              reference aggregations. Neither is a gold standard for the other.
              An aggregate Indian figure also averages over substantial internal
              population structure, and results say so.
            </p>
          </Card>
        </div>
      </Reveal>

      <Reveal as="section" delay={60} className="space-y-5">
        <SectionHeading
          title="How a result is produced"
          lead="Five steps, in order. Each one can end the pipeline by reporting absence."
        />
        <Card>
          <PipelineDiagram />
        </Card>
        <ol className="grid gap-4 md:grid-cols-2">
          {STEPS.map((s, i) => (
            <li key={s.title}>
              <Card className="lift h-full">
                <div className="flex items-baseline gap-3">
                  <span className="font-mono text-xs font-semibold tabular-nums text-accent">
                    {String(i + 1).padStart(2, "0")}
                  </span>
                  <h3 className="text-[15px] font-semibold tracking-tight">
                    {s.title}
                  </h3>
                </div>
                <p className="mt-2.5 text-sm leading-relaxed text-muted">{s.body}</p>
              </Card>
            </li>
          ))}
        </ol>
      </Reveal>

      <Reveal as="section" delay={60} className="space-y-5">
        <SectionHeading
          title="How the comparison is computed"
          lead="Conceptually, per allele reported by both sides. Nothing here runs when one side is silent."
        />
        <div className="grid gap-4 sm:grid-cols-3">
          <Stat
            label="Absolute difference"
            value="|indian − global|"
            hint="null if either side is missing"
          />
          <Stat
            label="Fold change"
            value="indian ÷ global"
            hint="null when the global figure is zero or absent"
          />
          <Stat
            label="Direction"
            value="higher / similar"
            hint="a label on the difference, never a claim of cause"
          />
        </div>
        <Card>
          <p className="text-sm leading-relaxed text-muted">
            Frequencies are compared as reported by each provider, on the alleles
            both providers named. Alleles present on only one side are listed but
            not differenced. Nothing is normalised across datasets, and no
            statistical significance is asserted — cohort composition, ascertainment,
            and dataset versions differ between providers, and BharatGenome does not
            have the metadata to correct for that.
          </p>
        </Card>
      </Reveal>

      <Reveal as="section" delay={60} className="space-y-5">
        <SectionHeading
          title="What confidence means here"
          lead="Confidence describes how well-supported the comparison is by the data that was actually returned. It is never a statement about clinical validity."
        />
        <div className="grid gap-3 sm:grid-cols-2">
          {CONFIDENCE.map((c) => (
            <Card key={c.level} className="h-full">
              <Badge tone={c.tone}>{c.level}</Badge>
              <p className="mt-2.5 text-sm leading-relaxed text-muted">{c.body}</p>
            </Card>
          ))}
        </div>
      </Reveal>

      <Reveal as="section" delay={60} className="space-y-5">
        <SectionHeading
          title="Where real data providers fit"
          lead="Providers are the only components permitted to produce a genomic number. Each is off until its endpoint is configured, so an unconfigured system reports absence instead of estimating."
        />
        <Suspense
          fallback={
            <Card>
              <p className="text-sm text-muted">Loading provider status…</p>
            </Card>
          }
        >
          <ProviderStatusTable />
        </Suspense>
        <p className="text-sm leading-relaxed text-muted">
          The provider contract, the HTTP shape a data service must implement,
          and the steps to add a new population or literature provider are
          documented in{" "}
          <code className="font-mono text-xs">docs/data-providers.md</code> and{" "}
          <code className="font-mono text-xs">docs/architecture.md</code>.
        </p>
      </Reveal>

      <Reveal as="section" delay={60} className="space-y-5">
        <SectionHeading
          title="How literature is incorporated"
          lead="Gene or variant → literature search with population context → relevant papers → evidence summary."
        />
        <Card>
          <p className="text-sm leading-relaxed text-muted">
            Literature is retrieved from a configured provider and listed with
            its identifiers and the population context used to find it.
            BharatGenome does not generate citations, PMIDs, abstracts, or
            conclusions, and does not summarise papers it has not retrieved. When
            no literature provider is configured, the section states that and
            lists nothing.
          </p>
        </Card>
      </Reveal>

      <Reveal as="section" delay={60} className="space-y-4">
        <SectionHeading title="Limitations of this version" />
        <div className="grid gap-3 md:grid-cols-2">
          <Callout title="Research prototype">
            BharatGenome is a research and educational prototype. It does not
            provide diagnosis, treatment advice, disease prediction, or clinical
            decision support, and must not be used for clinical purposes.
          </Callout>
          <Callout title="No bundled genomic datasets">
            This repository contains no downloaded genomic datasets and no
            synthetic stand-ins for one. Any numbers you see in a result came
            from a live configured provider at request time.
          </Callout>
          <Callout title="Absence is reported, not filled in">
            When a provider is unconfigured, has no record, or errors, the result
            says which and why. No value is imputed, defaulted, or carried over
            from the other population.
          </Callout>
          <Callout title="Aggregates only">
            All figures are population aggregates. No individual-level genetic
            data is collected, processed, or stored anywhere in the system.
          </Callout>
        </div>
      </Reveal>

      <Reveal as="section" delay={60} className="space-y-4">
        <SectionHeading
          title="Explicitly out of scope"
          lead="Things this system will not do, by design, and which no amount of provider configuration would enable."
        />
        <Card>
          <ul className="space-y-2.5 text-sm leading-relaxed text-muted">
            {OUT_OF_SCOPE.map((item) => (
              <li key={item} className="flex gap-2.5">
                <span aria-hidden className="mt-0.5 shrink-0 text-warn">
                  ✕
                </span>
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </Card>
        <p className="text-sm text-muted">
          See also the{" "}
          <Link href="/learn-genomics" className="font-medium text-fg underline">
            Learn Genomics
          </Link>{" "}
          section for the terminology used on this page, or{" "}
          <Link href="/explore" className="font-medium text-fg underline">
            Explore
          </Link>{" "}
          for the structure a result takes.
        </p>
      </Reveal>
    </div>
  );
}
