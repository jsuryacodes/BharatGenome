import type { Metadata } from "next";
import Link from "next/link";
import { Callout, Card, SectionHeading } from "@/components/ui";
import { Reveal } from "@/components/reveal";
import { BaseSwap } from "@/features/learn-genomics/base-swap";
import { ConceptCard } from "@/features/learn-genomics/concept-card";
import { ConceptFlow } from "@/features/learn-genomics/concept-flow";
import { LADDER } from "@/features/learn-genomics/ladder";
import { CONCEPT_COUNT, CONCEPT_GROUPS } from "@/features/learn-genomics/concepts";
import { CHAPTERS, CHAPTER_COUNT } from "@/features/learn-genomics/journey/chapters";
import { LearnGenomicsJourney } from "@/features/learn-genomics/journey/journey";
import { HierarchyDiagram } from "@/features/learn-genomics/journey/ui/hierarchy";

export const metadata: Metadata = {
  title: "Learn Genomics",
  description:
    "A scroll-driven 3D journey from a single nucleotide to the genomic representation problem BharatGenome addresses — nucleotide, DNA, gene, chromosome, genome, variation, populations, allele frequency, reference genomes.",
};

const STEP_OF = new Map<string, number>(
  LADDER.map((s, i) => [s.id, i + 1] as [string, number]),
);

/** The chapters worth naming up front, so the reader knows what they are in for. */
const PREVIEW = [0, 2, 4, 5, 6, 8, 12, 14, 17].map((i) => CHAPTERS[i].label);

export default function LearnGenomicsPage() {
  return (
    <div className="space-y-20 sm:space-y-24">
      <header className="pt-1">
        <SectionHeading
          level={1}
          eyebrow="Supporting section"
          title="Learn genomics by travelling through it"
          lead={`A ${CHAPTER_COUNT}-chapter journey, controlled entirely by scrolling. It starts inside a single molecule and ends at the question BharatGenome exists to answer. No biology background is assumed.`}
        />
        <div className="mt-6 flex flex-wrap items-center gap-x-2 gap-y-1.5 text-[13px] text-muted">
          {PREVIEW.map((label, i) => (
            <span key={label} className="flex items-center gap-2">
              {i > 0 && (
                <span aria-hidden className="text-border">
                  →
                </span>
              )}
              {label}
            </span>
          ))}
        </div>
      </header>

      <LearnGenomicsJourney />

      {/* -------------------------------------------------------- the recap */}
      <section className="space-y-6">
        <Reveal>
          <SectionHeading
            eyebrow="What you just travelled through"
            title="One thing inside the next"
            lead="Every level of that journey is contained in the one above it. This is the relationship worth keeping."
          />
        </Reveal>

        <Reveal delay={60}>
          <div className="grid gap-4 md:grid-cols-2">
            <Card className="h-full">
              <h3 className="text-base font-semibold">The hierarchy</h3>
              <div className="mt-4">
                <HierarchyDiagram />
              </div>
              <p className="mt-4 text-sm leading-relaxed text-muted">
                A gene is a region of DNA. A chromosome is that DNA packaged. A
                genome is the complete set. Nothing on this list is a separate
                object from the one above it.
              </p>
            </Card>
            <Card className="h-full">
              <h3 className="text-base font-semibold">
                And why representation follows from it
              </h3>
              <ul className="mt-4 space-y-2.5 text-sm leading-relaxed text-muted">
                <li>
                  <span className="font-medium text-fg">
                    People differ at specific positions.
                  </span>{" "}
                  Those differences are variants, and each version found at a
                  position is an allele.
                </li>
                <li>
                  <span className="font-medium text-fg">
                    Allele frequencies are per population.
                  </span>{" "}
                  The same position can be common in one group and rare in
                  another.
                </li>
                <li>
                  <span className="font-medium text-fg">
                    Reference resources are built from whoever was sequenced.
                  </span>{" "}
                  Where a population is thinly covered, its variation is easier
                  to miss and harder to interpret.
                </li>
                <li>
                  <span className="font-medium text-fg">
                    That is the gap BharatGenome reports on
                  </span>{" "}
                  — not by claiming a number, but by putting Indian and global
                  evidence side by side with their provenance attached.
                </li>
              </ul>
            </Card>
          </div>
        </Reveal>

        <Reveal delay={100}>
          <div className="flex flex-wrap items-center gap-3 rounded-xl border border-border bg-bg-deep p-5">
            <p className="min-w-0 flex-1 text-sm leading-relaxed text-muted">
              That is the whole idea. The next step is to run it on a real gene
              or variant.
            </p>
            <div className="flex flex-wrap gap-3">
              <Link
                href="/explore"
                className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-white transition-opacity hover:opacity-90"
              >
                Explore a gene or variant
              </Link>
              <Link
                href="/methodology"
                className="rounded-lg border border-border bg-surface px-4 py-2 text-sm font-semibold transition-colors hover:border-accent/40 hover:text-accent"
              >
                Methodology
              </Link>
            </div>
          </div>
        </Reveal>

        <Reveal delay={140}>
          <ConceptFlow />
        </Reveal>
      </section>

      {/* ---------------------------------------------------- the vocabulary */}
      <section className="space-y-12">
        <Reveal>
          <SectionHeading
            eyebrow="Reference"
            title="The vocabulary in full"
            lead={`The journey introduces the ${CHAPTER_COUNT} ideas you need to read a comparison. These ${CONCEPT_COUNT} entries are the rest of the vocabulary — the terms that appear in a result, in the literature, and in the methodology.`}
          />
        </Reveal>

        {CONCEPT_GROUPS.map((group, gi) => (
          <Reveal key={group.id} delay={gi === 0 ? 0 : 60}>
            <section id={group.id} className="scroll-mt-24 space-y-5">
              <SectionHeading title={group.title} lead={group.lead} />
              <div className="grid gap-4 md:grid-cols-2">
                {group.concepts.map((concept) => (
                  <ConceptCard
                    key={concept.id}
                    concept={concept}
                    step={STEP_OF.get(concept.id)}
                  />
                ))}
              </div>
              {group.id === "variation" && (
                <div className="pt-1">
                  <BaseSwap />
                </div>
              )}
            </section>
          </Reveal>
        ))}

        <Callout title="A note on scope">
          This section explains terminology so the comparison in{" "}
          <Link href="/explore" className="font-medium text-fg underline">
            Explore
          </Link>{" "}
          is readable without a genetics background. The 3D journey is a teaching
          visualisation: the molecular models are faithful educational
          abstractions rather than molecularly exact simulations, and every
          example number in it is labelled illustrative. It is educational
          material, not medical information, and none of it is diagnostic
          guidance.
        </Callout>
      </section>
    </div>
  );
}
