import type { Metadata } from "next";
import { SectionHeading } from "@/components/ui";
import { ExploreClient } from "@/features/explore/explore-client";

export const metadata: Metadata = {
  title: "Explore",
  description:
    "Search a gene, variant, or rsID and compare Indian population evidence against global reference evidence.",
};

export default function ExplorePage() {
  return (
    <div className="space-y-8">
      <SectionHeading
        eyebrow="Explore"
        title="Compare Indian and global genomic evidence"
        lead="Enter a gene symbol, a variant, or an rsID. BharatGenome queries each configured population provider, compares what they return, and reports how far the result can be trusted."
      />
      <ExploreClient />
    </div>
  );
}
