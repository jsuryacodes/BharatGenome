import type { Concept } from "./concept-card";
import {
  BaseLadder,
  BaseStrip,
  Chips,
  DotGrid,
  PeopleStrip,
  ReferenceTemplate,
  TwoBars,
} from "./concept-card";

export interface ConceptGroup {
  id: string;
  title: string;
  lead: string;
  concepts: Concept[];
}

export const CONCEPT_GROUPS: ConceptGroup[] = [
  {
    id: "basics",
    title: "1 · The basics",
    lead: "The vocabulary for talking about what is inside a cell.",
    concepts: [
      {
        id: "dna",
        term: "What is DNA?",
        simple:
          "DNA is a long chemical instruction manual carried inside almost every cell in your body. It holds the information a cell needs to build and run itself.",
        analogy:
          "a very long book written in a four-letter alphabet, copied into every room of a house.",
        visual: <BaseLadder variantRung={-1} />,
        whyItMatters:
          "Everything BharatGenome compares is ultimately a difference in this text between groups of people.",
      },
      {
        id: "acgt",
        term: "A, C, G and T",
        simple:
          "DNA is written with only four letters — A, C, G and T, called bases. Their order along the strand is what carries the information.",
        analogy:
          "an alphabet with four letters instead of twenty-six. Meaning comes from the order, not the number of letters.",
        visual: <BaseStrip highlight={2} />,
        whyItMatters:
          "When we say a population carries 'A' or 'G' at a position, these are the letters we mean.",
      },
      {
        id: "chromosome",
        term: "What is a chromosome?",
        simple:
          "DNA is not one loose strand. It is packaged into 46 bundles called chromosomes — 23 inherited from each parent.",
        analogy:
          "chapters of the book, each bound separately so the whole thing stays organised.",
        visual: <Chips items={["chr1", "chr2", "…", "chr22", "chrX", "chrY"]} />,
        whyItMatters:
          "A variant is located by chromosome and position — that coordinate is how two datasets know they are talking about the same spot.",
      },
      {
        id: "gene",
        term: "What is a gene?",
        simple:
          "A gene is a stretch of DNA with a job — usually the recipe for one protein. Humans have roughly 20,000 of them.",
        analogy:
          "one recipe inside the cookbook. The whole book is not a recipe; a specific passage is.",
        visual: <Chips items={["MTHFR", "BRCA1", "CYP2C19", "HBB"]} />,
        whyItMatters:
          "Searching a gene symbol in Explore is usually how a researcher starts, because genes are the unit most research is organised around.",
      },
      {
        id: "genome",
        term: "What is a genome?",
        simple:
          "A genome is the complete set of DNA in one organism — all the chromosomes, all the genes, and everything in between.",
        analogy: "the entire cookbook, not just one recipe.",
        whyItMatters:
          "'Genomic representation' is about whose whole genomes were read to build the datasets everyone else relies on.",
      },
    ],
  },
  {
    id: "variation",
    title: "2 · How people differ",
    lead: "Any two people are over 99% identical in DNA. This section is about the rest.",
    concepts: [
      {
        id: "variant",
        term: "What is a genetic variant?",
        simple:
          "A variant is a spot where people's DNA differs — one letter swapped, or a short stretch inserted or deleted.",
        analogy:
          "a typo that appears in some printings of a book but not others. Most typos change nothing; a few change the meaning.",
        visual: <PeopleStrip />,
        whyItMatters:
          "Variants are the objects BharatGenome compares. How common a variant is can differ a lot between populations.",
      },
      {
        id: "snp",
        term: "What is a SNP?",
        simple:
          "A SNP (single nucleotide polymorphism) is the most common kind of variant: exactly one letter differs, and that difference is reasonably common in at least some population.",
        analogy: "a single-character typo, as opposed to a whole missing paragraph.",
        visual: <BaseStrip highlight={3} />,
        whyItMatters:
          "Most frequency comparisons — and most of the research that depends on them — are about SNPs.",
      },
      {
        id: "allele",
        term: "What is an allele?",
        simple:
          "An allele is one of the alternative versions found at a variant position. If some people have A there and others have G, then A and G are the two alleles.",
        analogy:
          "the two spellings of a word that both appear in print — 'colour' and 'color'. Each spelling is an allele.",
        visual: <BaseLadder variantRung={2} />,
        whyItMatters:
          "The Indian-vs-global comparison is literally a comparison of how common each allele is.",
      },
      {
        id: "population",
        term: "What is a population?",
        simple:
          "In genomics, a population is a group of people studied together, usually because of shared ancestry or geography. A frequency is always a statement about a specific population.",
        analogy:
          "a survey sample. 'What do people think?' is meaningless until you say which people were asked.",
        whyItMatters:
          "India is not one population — it is many, with deep structure. Even 'Indian' is a simplification, and BharatGenome says so on every result.",
      },
      {
        id: "allele-frequency",
        term: "What is allele frequency?",
        simple:
          "Allele frequency is how common one allele is in a group of people, written as a percentage. If 60% of the copies counted in a group are A and 40% are G, those are the allele frequencies.",
        analogy:
          "asking a crowd which spelling they use and reporting the split. The answer describes that crowd — ask a different crowd and you may get a different split.",
        visual: (
          <DotGrid
            percent={60}
            caption="60 of 100 copies counted in this group are A — that is a 60% allele frequency. Ask a different group and the picture changes."
          />
        ),
        whyItMatters:
          "This is the single number at the heart of BharatGenome. The whole product exists because it is not the same everywhere.",
      },
      {
        id: "rsid",
        term: "What is an rsID?",
        simple:
          "An rsID (like rs1801133) is a stable public identifier for a known variant, so different databases can refer to the same position without ambiguity.",
        analogy:
          "an ISBN for a book. Different shops, different catalogues, same number.",
        whyItMatters:
          "It is the cleanest way to ask two different datasets about exactly the same variant — which is what a comparison requires.",
      },
    ],
  },
  {
    id: "populations",
    title: "3 · Reference data",
    lead: "Where the numbers in genomics actually come from — and whom they describe.",
    concepts: [
      {
        id: "reference-genome",
        term: "What is a reference genome?",
        simple:
          "A reference genome is one agreed-upon sequence used as a shared coordinate system, so everyone can describe positions the same way. It is a map, not an ideal or 'correct' genome.",
        analogy:
          "street numbering for a city. Useful because everyone agrees on it, not because house number 1 is the best house.",
        visual: <ReferenceTemplate />,
        whyItMatters:
          "Coordinates come from the reference. It is a standard for locating things, and should not be read as what a genome 'should' look like.",
      },
      {
        id: "reference-panel",
        term: "What is a reference panel?",
        simple:
          "A reference panel is a collection of already-sequenced genomes used as a lookup table to fill in or interpret new data.",
        analogy:
          "a phrasebook compiled from certain speakers. It works well for dialects it covers and poorly for ones it does not.",
        whyItMatters:
          "If a panel contains few Indian genomes, the results it produces for Indian samples are weaker — a direct, practical consequence of representation.",
      },
      {
        id: "imputation",
        term: "What is genotype imputation?",
        simple:
          "Imputation fills in variants that were not directly measured, by inferring them from nearby measured variants using a reference panel.",
        analogy:
          "autocomplete. It guesses the rest of the word from the letters typed — and it guesses much better in a language it was trained on.",
        whyItMatters:
          "Imputation quality depends on the panel matching the person. Under-represented populations get less accurate imputation.",
      },
      {
        id: "ld",
        term: "What is linkage disequilibrium?",
        simple:
          "Nearby variants tend to be inherited together, so knowing one often tells you about another. That statistical tendency is called linkage disequilibrium, or LD.",
        analogy:
          "words that usually travel together in a phrase. Hear the first and you can often guess the second — but which words pair up differs by dialect.",
        whyItMatters:
          "LD patterns differ between populations, so a result anchored to one population's LD structure may not point at the same thing in another.",
      },
    ],
  },
  {
    id: "methods",
    title: "4 · What researchers build on top",
    lead: "The methods that inherit whatever population the underlying data came from.",
    concepts: [
      {
        id: "gwas",
        term: "What is GWAS?",
        simple:
          "A genome-wide association study scans many variants across many people to find positions statistically associated with a trait or condition.",
        analogy:
          "comparing two large groups' shopping lists to spot items that show up far more often in one.",
        whyItMatters:
          "GWAS results reflect the cohort that was studied. If Indian cohorts are absent, the associations found may not be the ones that matter here.",
      },
      {
        id: "prs",
        term: "What is a polygenic risk score?",
        simple:
          "A polygenic risk score adds up the small effects of many variants into a single number summarising a person's genetic predisposition relative to a studied group.",
        analogy:
          "a credit score built from many small signals — and calibrated on one particular set of customers.",
        whyItMatters:
          "PRS are known to lose accuracy when applied to populations unlike the one they were derived from. That loss is the representation problem in its most visible form.",
      },
      {
        id: "pharmacogenomics",
        term: "What is pharmacogenomics?",
        simple:
          "Pharmacogenomics studies how genetic differences affect the way people process medicines — how fast a drug is broken down, for example.",
        analogy:
          "different people metabolising caffeine at different rates. Same cup, different effect.",
        whyItMatters:
          "The frequency of relevant variants differs between populations, so population-specific frequency data has direct research value here. BharatGenome reports frequencies only; it gives no clinical or dosing guidance.",
      },
    ],
  },
  {
    id: "representation",
    title: "5 · The representation problem",
    lead: "Everything above, pointed at the question BharatGenome exists to address.",
    concepts: [
      {
        id: "population-representation",
        term: "What does population representation mean?",
        simple:
          "Population representation is about whose genomes are actually in the datasets that research depends on. A well-represented population is one whose diversity is genuinely captured.",
        analogy:
          "a national survey that mostly polled one region. The findings are real, but they describe that region best.",
        visual: (
          <TwoBars
            left={0.15}
            right={0.85}
            leftLabel="Under-rep."
            rightLabel="Well-rep."
          />
        ),
        whyItMatters:
          "This is the core problem statement. India's share of global genomic reference data is far smaller than its share of human genetic diversity.",
      },
      {
        id: "transferability",
        term: "What does transferability mean?",
        simple:
          "Transferability is whether a finding established in one population still holds in another. Many genomic findings transfer only partially.",
        analogy:
          "a recipe developed at sea level. It still works in the mountains, but not without adjustment.",
        whyItMatters:
          "BharatGenome's comparison is a transferability check: does the global number describe the Indian population, or not?",
      },
      {
        id: "why-differ",
        term: "Why can genomic findings behave differently across populations?",
        simple:
          "Because allele frequencies differ, LD patterns differ, and which variants were even measured differs. A method tuned on one population inherits all three assumptions.",
        analogy:
          "a spell-checker trained on one dialect. It is not broken — it is simply calibrated for someone else.",
        whyItMatters:
          "It explains why this is a methodological issue with measurable consequences, not a matter of fairness alone.",
      },
      {
        id: "why-india",
        term: "Why does Indian genomic representation matter?",
        simple:
          "India holds a large share of humanity and a distinctive, highly structured pattern of genetic diversity shaped by its population history. That diversity is thinly covered in widely used reference resources.",
        analogy:
          "a library with one wall of shelves left largely unfilled — you cannot tell what you are missing until you look.",
        visual: <Chips items={["many groups", "deep structure", "thin coverage"]} />,
        whyItMatters:
          "It is the reason BharatGenome makes Indian evidence the default side of every comparison rather than an optional filter.",
      },
      {
        id: "approach",
        term: "How BharatGenome approaches this problem",
        simple:
          "BharatGenome puts Indian and global evidence side by side for the same query, explains the difference in plain language, links supporting literature, and states the provenance, confidence and limits of every figure. When a provider has no data, it says so instead of estimating.",
        analogy:
          "a second opinion printed next to the first, with both doctors' credentials attached.",
        whyItMatters:
          "Making the gap visible and quantified is what turns a known problem into something a researcher can act on.",
      },
    ],
  },
];

export const CONCEPT_COUNT = CONCEPT_GROUPS.reduce(
  (n, g) => n + g.concepts.length,
  0,
);
