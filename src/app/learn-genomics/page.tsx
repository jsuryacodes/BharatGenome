import type { Metadata } from "next";
import Link from "next/link";
import { Callout, SectionHeading } from "@/components/ui";
import { ConceptCard } from "@/features/learn-genomics/concept-card";
import { ConceptFlow } from "@/features/learn-genomics/concept-flow";
import { CONCEPT_COUNT, CONCEPT_GROUPS } from "@/features/learn-genomics/concepts";

export const metadata: Metadata = {
  title: "Learn Genomics",
  description:
    "The genomics vocabulary needed to read a BharatGenome comparison — DNA through allele frequency, reference panels, and population representation.",
};

export default function LearnGenomicsPage() {
  return (
    <div className="space-y-14">
      <div>
        <SectionHeading
          eyebrow="Supporting section"
          title="Learn Genomics"
          lead={`${CONCEPT_COUNT} ideas, in plain language, that make a BharatGenome comparison readable. This is a supporting guide inside BharatGenome — the product itself is Explore.`}
        />
        <nav className="mt-6 flex flex-wrap gap-2">
          {CONCEPT_GROUPS.map((g) => (
            <a
              key={g.id}
              href={`#${g.id}`}
              className="rounded-full border border-border bg-surface px-3 py-1.5 text-sm text-muted transition-colors hover:border-accent/40 hover:text-fg"
            >
              {g.title}
            </a>
          ))}
        </nav>
      </div>

      {CONCEPT_GROUPS.map((group) => (
        <section key={group.id} id={group.id} className="scroll-mt-20 space-y-5">
          <SectionHeading title={group.title} lead={group.lead} />
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {group.concepts.map((concept) => (
              <ConceptCard key={concept.id} concept={concept} />
            ))}
          </div>
        </section>
      ))}

      <section className="space-y-5">
        <SectionHeading
          eyebrow="Putting it together"
          title="From DNA to a research insight"
          lead="Each idea above is one link in the chain BharatGenome follows every time you run a search."
        />
        <ConceptFlow />
      </section>

      <Callout title="A note on scope">
        This section explains terminology so the comparison in{" "}
        <Link href="/explore" className="font-medium text-fg underline">
          Explore
        </Link>{" "}
        is readable without a genetics background. It is educational material,
        not medical information, and none of it is diagnostic guidance.
      </Callout>
    </div>
  );
}
