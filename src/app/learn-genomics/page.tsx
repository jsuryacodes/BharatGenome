import type { Metadata } from "next";
import Link from "next/link";
import { Callout, SectionHeading } from "@/components/ui";
import { Reveal } from "@/components/reveal";
import { BaseSwap } from "@/features/learn-genomics/base-swap";
import { ConceptCard } from "@/features/learn-genomics/concept-card";
import { ConceptFlow } from "@/features/learn-genomics/concept-flow";
import { LADDER } from "@/features/learn-genomics/ladder";
import { LadderRail } from "@/features/learn-genomics/ladder-rail";
import { CONCEPT_COUNT, CONCEPT_GROUPS } from "@/features/learn-genomics/concepts";

export const metadata: Metadata = {
  title: "Learn Genomics",
  description:
    "The genomics vocabulary needed to read a BharatGenome comparison — DNA through allele frequency, reference panels, and population representation.",
};

const STEP_OF = new Map<string, number>(
  LADDER.map((s, i) => [s.id, i + 1] as [string, number]),
);

export default function LearnGenomicsPage() {
  return (
    <div className="space-y-12">
      <div>
        <SectionHeading
          eyebrow="Supporting section"
          title="Learn Genomics"
          lead={`A guided ladder of ${CONCEPT_COUNT} ideas, in plain language, that makes a BharatGenome comparison readable. Start at DNA, finish at the comparison itself. This is a supporting guide — the product is Explore.`}
        />
      </div>

      <div className="lg:grid lg:grid-cols-[12rem_minmax(0,1fr)] lg:gap-10">
        <LadderRail />

        <div className="min-w-0 space-y-14">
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

          <Reveal as="section" className="space-y-5">
            <SectionHeading
              eyebrow="Putting it together"
              title="From DNA to a research insight"
              lead="Each idea above is one link in the chain BharatGenome follows every time you run a search."
            />
            <ConceptFlow />
          </Reveal>

          <Callout title="A note on scope">
            This section explains terminology so the comparison in{" "}
            <Link href="/explore" className="font-medium text-fg underline">
              Explore
            </Link>{" "}
            is readable without a genetics background. It is educational
            material, not medical information, and none of it is diagnostic
            guidance.
          </Callout>
        </div>
      </div>
    </div>
  );
}
