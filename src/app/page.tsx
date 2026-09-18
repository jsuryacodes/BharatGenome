import Link from "next/link";
import { Badge, Callout, Card, SectionHeading } from "@/components/ui";
import { IllustrativeComparison } from "@/features/population-comparison/illustrative-comparison";

const PROBLEM = [
  {
    title: "Reference data skews to a few populations",
    body: "Most large genomic datasets were built from a relatively narrow set of populations. India — roughly a fifth of humanity, with deep and highly structured genetic diversity — is thinly represented in them.",
  },
  {
    title: "A frequency is only true of the group it came from",
    body: "How common a DNA variant is differs between populations. Read a global average as if it described an Indian population and the number can be materially off.",
  },
  {
    title: "The error travels downstream",
    body: "Variant filtering, reference panels, imputation, association studies, and risk scores all inherit the population they were built on. Findings do not automatically transfer.",
  },
];

const JOURNEY = [
  { step: "Search", body: "a gene symbol, a variant, or an rsID" },
  { step: "Compare", body: "Indian population evidence against global reference evidence" },
  { step: "Understand", body: "what the difference means, in plain language" },
  { step: "Check", body: "supporting literature and where every number came from" },
  { step: "Judge", body: "confidence, coverage gaps, and stated limitations" },
];

export default function HomePage() {
  return (
    <div className="space-y-20">
      {/* Hero */}
      <section>
        <Badge tone="indian">Population-aware genomics</Badge>
        <h1 className="mt-4 max-w-3xl text-4xl font-semibold leading-[1.1] tracking-tight sm:text-5xl">
          Genomic reference data does not represent India equally.
          <span className="block text-muted">
            BharatGenome makes that gap visible, and usable.
          </span>
        </h1>
        <p className="mt-5 max-w-2xl text-[17px] leading-relaxed text-muted">
          Search a gene, variant, or rsID. BharatGenome puts Indian population
          evidence side by side with global reference evidence, explains the
          difference in plain language, and shows you exactly where each number
          came from and how far it can be trusted.
        </p>
        <div className="mt-7 flex flex-wrap gap-3">
          <Link
            href="/explore"
            className="rounded-lg bg-accent px-5 py-2.5 text-sm font-semibold text-white transition-opacity hover:opacity-90"
          >
            Explore a gene or variant
          </Link>
          <Link
            href="/learn-genomics"
            className="rounded-lg border border-border bg-surface px-5 py-2.5 text-sm font-semibold transition-colors hover:border-accent/40"
          >
            New to genomics? Start here
          </Link>
        </div>
      </section>

      {/* Problem */}
      <section className="space-y-6">
        <SectionHeading
          eyebrow="The problem"
          title="Global genomic resources are not automatically representative of India"
          lead="Nothing here is a criticism of those datasets — they are foundational. The issue is what happens when their numbers are reused as though they described every population."
        />
        <div className="grid gap-4 md:grid-cols-3">
          {PROBLEM.map((p) => (
            <Card key={p.title}>
              <h3 className="text-base font-semibold">{p.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-muted">{p.body}</p>
            </Card>
          ))}
        </div>
      </section>

      {/* What a comparison looks like */}
      <section className="space-y-6">
        <SectionHeading
          eyebrow="What you get"
          title="A comparison a non-specialist can read"
          lead="Allele frequency is the core idea: at one position in the DNA, how common is each letter in a given group of people? BharatGenome shows both groups on the same scale."
        />
        <IllustrativeComparison />
      </section>

      {/* Solution / journey */}
      <section className="space-y-6">
        <SectionHeading
          eyebrow="The solution"
          title="A research workflow, not a fact sheet"
          lead="BharatGenome is a population-aware genomic research interface. It compares Indian and broader global genomic evidence and reports representation differences with their provenance and limits attached."
        />
        <ol className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {JOURNEY.map((j, i) => (
            <li
              key={j.step}
              className="rounded-xl border border-border bg-surface p-4"
            >
              <span className="text-xs font-semibold text-accent">
                Step {i + 1}
              </span>
              <p className="mt-1 font-semibold">{j.step}</p>
              <p className="mt-1 text-sm leading-relaxed text-muted">{j.body}</p>
            </li>
          ))}
        </ol>
      </section>

      {/* Scope */}
      <section className="grid gap-4 md:grid-cols-2">
        <Card>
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
        <Card>
          <h3 className="text-base font-semibold">What this is not</h3>
          <ul className="mt-3 space-y-2 text-sm leading-relaxed text-muted">
            <li>Not a diagnostic or clinical decision support tool.</li>
            <li>Not a source of treatment advice or disease prediction.</li>
            <li>
              Not a store of individual-level genetic data — BharatGenome holds
              none.
            </li>
          </ul>
        </Card>
      </section>

      <Callout title="Current status: provider integrations are not yet connected">
        This build ships the product, the comparison architecture, and the
        provider contracts. No genomic datasets are bundled in this repository
        and no scientific results are invented. Until a real provider is
        configured, Explore reports that plainly rather than showing a number it
        cannot stand behind. See{" "}
        <Link href="/methodology" className="font-medium text-fg underline">
          Methodology
        </Link>{" "}
        for exactly where real data will plug in.
      </Callout>
    </div>
  );
}
