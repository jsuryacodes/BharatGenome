/** The guided progression through the page. Every id must exist as a
 *  concept anchor in concepts.tsx — the rail and the flow both link to it. */
export const LADDER = [
  { id: "dna", label: "DNA", note: "the instructions" },
  { id: "gene", label: "Gene", note: "a stretch with a job" },
  { id: "genome", label: "Genome", note: "the whole set" },
  { id: "variant", label: "Genetic variation", note: "where people differ" },
  { id: "allele", label: "Allele", note: "which letter you carry" },
  { id: "population", label: "Population", note: "whom we measured" },
  {
    id: "allele-frequency",
    label: "Allele frequency",
    note: "how common, in that group",
  },
  {
    id: "reference-genome",
    label: "Reference genome",
    note: "the shared coordinate map",
  },
  {
    id: "population-representation",
    label: "Representation",
    note: "whose genomes are in the data",
  },
  {
    id: "why-india",
    label: "India's genomic diversity",
    note: "large, structured, thinly covered",
  },
  { id: "approach", label: "BharatGenome", note: "the gap, quantified" },
] as const;
