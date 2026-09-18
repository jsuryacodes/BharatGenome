/**
 * The Learn Genomics journey — single source of truth.
 *
 * Every chapter is one scroll stage. `camera` is the pose at the *start* of the
 * chapter; the rig interpolates from it toward the next chapter's pose across
 * the chapter, so the camera never fully stops moving. `vh` is the scroll
 * length of the stage, which is what makes a hero moment feel longer than a
 * connecting beat.
 *
 * Content rules that this file enforces by construction:
 *  - one term, one sentence of definition, one optional "why it matters"
 *  - anything with example numbers carries `illustrative: true`
 *  - `rung` names the level of the biological hierarchy the chapter sits at,
 *    which is what drives the persistent hierarchy ladder in the UI
 */

export type Vec3 = readonly [number, number, number];

export interface CameraPose {
  /** Camera position in world space. */
  pos: Vec3;
  /** Point the camera looks at. */
  target: Vec3;
  /** Vertical field of view in degrees. */
  fov: number;
}

/** Rungs of the biological hierarchy, deepest first. */
export const RUNGS = [
  "nucleotide",
  "base",
  "sequence",
  "gene",
  "dna",
  "chromosome",
  "genome",
  "population",
] as const;

export type Rung = (typeof RUNGS)[number];

export const RUNG_LABEL: Record<Rung, string> = {
  nucleotide: "Nucleotides",
  base: "Bases",
  sequence: "DNA sequence",
  gene: "Genes",
  dna: "DNA",
  chromosome: "Chromosomes",
  genome: "Genome",
  population: "Populations",
};

export interface Chapter {
  id: string;
  /** Act grouping, used by the chapter rail. */
  act: string;
  /** Short label for the chapter rail. */
  label: string;
  /** The term being taught, as a display heading. */
  term: string;
  /** One sentence. Plain language. No jargon that has not been introduced. */
  definition: string;
  /** One short supporting line. Optional by design. */
  why?: string;
  /** Rendered as a monospace aside — a sequence, a ratio, a caption. */
  aside?: string;
  /** Marks example numbers so they are never read as measured data. */
  illustrative?: boolean;
  /** Terminology this chapter introduces, shown as chips. */
  terms?: string[];
  /** Scroll length of the stage, in viewport heights. */
  vh: number;
  camera: CameraPose;
  rung: Rung;
}

/* Recurring camera framings, so related chapters share a visual language. */
const MACRO: CameraPose = { pos: [0, 0.1, 4.6], target: [0, 0, 0], fov: 34 };

export const CHAPTERS: readonly Chapter[] = [
  {
    id: "nucleotide",
    act: "The molecule",
    label: "Nucleotide",
    term: "Nucleotide",
    definition:
      "A nucleotide is one building block of DNA: a phosphate group, a sugar, and a nitrogenous base, joined together.",
    why: "Chain millions of them end to end and you have a strand of DNA.",
    terms: ["Nucleotide", "Phosphate", "Sugar", "Base"],
    vh: 170,
    camera: MACRO,
    rung: "nucleotide",
  },
  {
    id: "bases",
    act: "The molecule",
    label: "The four bases",
    term: "A, T, G, C",
    definition:
      "DNA uses four bases — adenine, thymine, guanine and cytosine. Adenine always pairs with thymine, and guanine always pairs with cytosine.",
    why: "Because the pairing is fixed, one strand always predicts the other.",
    aside: "A–T · G–C",
    terms: ["Adenine", "Thymine", "Guanine", "Cytosine", "Base pair"],
    vh: 210,
    camera: { pos: [0, 0.35, 5.8], target: [0, 0, 0], fov: 36 },
    rung: "base",
  },
  {
    id: "dna",
    act: "The molecule",
    label: "DNA",
    term: "DNA",
    definition:
      "DNA is a long molecule of two complementary strands of nucleotides, wound around each other into a double helix.",
    why: "Every idea in the rest of this page is about differences in this one molecule.",
    terms: ["DNA", "Double helix", "Strand"],
    vh: 230,
    camera: { pos: [1.1, 0.4, 7.0], target: [0, 0, 0], fov: 42 },
    rung: "dna",
  },
  {
    id: "sequence",
    act: "Reading it",
    label: "DNA sequence",
    term: "DNA sequence",
    definition:
      "The sequence is the order in which the bases occur along a strand.",
    why: "The information is carried by the order, not by the letters themselves.",
    aside: "A T G C A A T G — illustrative sequence",
    illustrative: true,
    terms: ["DNA sequence"],
    vh: 200,
    camera: { pos: [3.4, 0.2, 6.2], target: [0.4, 0, 0], fov: 38 },
    rung: "sequence",
  },
  {
    id: "gene",
    act: "Reading it",
    label: "Gene",
    term: "Gene",
    definition:
      "A gene is a region of DNA that carries the information for a functional product, such as a protein or a functional RNA.",
    why: "A gene is a stretch of the molecule, not a separate object floating beside it. Most of the genome lies outside genes.",
    terms: ["Gene"],
    vh: 220,
    camera: { pos: [2.0, 2.6, 12.0], target: [0, 1.2, 0], fov: 42 },
    rung: "gene",
  },
  {
    id: "chromosome",
    act: "Packaging",
    label: "Chromosome",
    term: "Chromosome",
    definition:
      "A chromosome is DNA wound around proteins and packaged into one organised structure.",
    why: "Packaging is how roughly two metres of DNA fits inside a single cell nucleus.",
    terms: ["Chromosome", "DNA packaging", "Chromatin"],
    vh: 250,
    camera: { pos: [0, 0.3, 11], target: [0, 0, 0], fov: 44 },
    rung: "chromosome",
  },
  {
    id: "genome",
    act: "Packaging",
    label: "Genome",
    term: "Genome",
    definition:
      "A genome is the complete set of genetic material in an organism — every chromosome, every gene, and everything in between.",
    why: "Nucleotide, DNA, gene, chromosome, genome: one thing nested inside the next.",
    terms: ["Genome", "Karyotype"],
    vh: 230,
    camera: { pos: [0, 0, 19], target: [0, 0, 0], fov: 46 },
    rung: "genome",
  },
  {
    id: "human-genome",
    act: "Packaging",
    label: "Human genome",
    term: "The human genome",
    definition:
      "A human genome is about three billion base pairs, held in 23 chromosome pairs, in almost every cell of the body.",
    why: "Everybody carries one. No two are identical.",
    terms: ["Human genome", "Base pair"],
    vh: 200,
    camera: { pos: [0, 0.3, 22], target: [0, 0.2, 0], fov: 44 },
    rung: "genome",
  },
  {
    id: "variation",
    act: "Difference",
    label: "Genetic variation",
    term: "Genetic variation",
    definition:
      "Genetic variation is the difference in DNA sequence between individuals.",
    why: "Any two people are more than 99% identical in sequence. Variation is the remainder.",
    terms: ["Genetic variation"],
    vh: 220,
    camera: { pos: [0, 0.2, 18], target: [0, 0.2, 0], fov: 42 },
    rung: "genome",
  },
  {
    id: "variant",
    act: "Difference",
    label: "Variant",
    term: "Variant",
    definition:
      "A variant is a position where one sequence differs from the sequence it is being compared against.",
    why: "A variant is not automatically harmful, protective, or meaningful. Most have no known effect at all.",
    aside: "A T G C · A A T G\nA T G C · G A T G",
    illustrative: true,
    terms: ["Variant", "SNP"],
    vh: 210,
    camera: { pos: [0, 0, 6.5], target: [0, 0, 0], fov: 36 },
    rung: "sequence",
  },
  {
    id: "allele",
    act: "Difference",
    label: "Allele",
    term: "Allele",
    definition:
      "An allele is one of the alternative versions of a sequence found at a given position.",
    why: "If some people carry A at a position and others carry G, then A and G are its two alleles.",
    illustrative: true,
    terms: ["Allele"],
    vh: 200,
    camera: { pos: [0, 0, 9.5], target: [0, 0, 0], fov: 40 },
    rung: "sequence",
  },
  {
    id: "population",
    act: "Populations",
    label: "Population",
    term: "Population",
    definition:
      "A population is a group of individuals considered together when studying genetic variation.",
    why: "A population is defined by the study that measures it, not by how anyone looks. It is a useful grouping with real limits.",
    terms: ["Population"],
    vh: 220,
    camera: { pos: [0, 1.5, 24], target: [0, 0, 0], fov: 46 },
    rung: "population",
  },
  {
    id: "allele-frequency",
    act: "Populations",
    label: "Allele frequency",
    term: "Allele frequency",
    definition:
      "Allele frequency is how common one allele is within a population.",
    why: "It is always a statement about a specific group of people. Ask a different group and the number can change.",
    aside: "A 60% · G 40% — illustrative",
    illustrative: true,
    terms: ["Allele frequency"],
    vh: 250,
    camera: { pos: [0, 0.8, 19], target: [0, 0.3, 0], fov: 42 },
    rung: "population",
  },
  {
    id: "populations-differ",
    act: "Populations",
    label: "Populations differ",
    term: "Populations are not identical",
    definition:
      "The same position can carry very different allele frequencies in different populations.",
    why: "A variant that is uncommon in one population may be common in another — which is why the population a number came from matters.",
    aside: "same position · three populations · illustrative",
    illustrative: true,
    vh: 230,
    camera: { pos: [0, 1.0, 21], target: [0, 0, 0], fov: 46 },
    rung: "population",
  },
  {
    id: "reference-genome",
    act: "Representation",
    label: "Reference genome",
    term: "Reference genome",
    definition:
      "A reference genome is an agreed representative sequence, used as a shared standard for describing and comparing genomes.",
    why: "It is a map everyone agrees on. It is not the genome of an average human, and not a 'correct' genome.",
    terms: ["Reference genome"],
    vh: 240,
    camera: { pos: [0, 0.4, 17], target: [0, 0, 0], fov: 42 },
    rung: "genome",
  },
  {
    id: "representation",
    act: "Representation",
    label: "Representation",
    term: "Genomic representation",
    definition:
      "Genomic representation is how well the diversity of real human populations is actually captured by the reference resources research depends on.",
    why: "Reference resources have historically not represented all populations equally. Where that coverage is thin, population-specific variation can be missed, underrepresented, or harder to interpret.",
    terms: ["Genomic representation", "Reference panel"],
    vh: 250,
    camera: { pos: [0, 1.2, 23], target: [0, 0, 0], fov: 48 },
    rung: "population",
  },
  {
    id: "india",
    act: "BharatGenome",
    label: "India",
    term: "India is extraordinarily diverse",
    definition:
      "India holds a large share of humanity and many long-separated populations, producing genetic structure that widely used reference resources cover thinly.",
    why: "'Indian' is itself a simplification — it is many populations, with deep structure between them.",
    vh: 230,
    camera: { pos: [0, 1.6, 25], target: [0, 0, 0], fov: 48 },
    rung: "population",
  },
  {
    id: "bharatgenome",
    act: "BharatGenome",
    label: "BharatGenome",
    term: "BharatGenome",
    definition:
      "BharatGenome exists so that genomic evidence for Indian populations can be read alongside global evidence, with the provenance and the limits of each number stated.",
    why: "The problem is not that India needs a genome. It is that genomic interpretation should account for populations that reference resources have historically underrepresented.",
    vh: 210,
    camera: { pos: [0, 1.2, 30], target: [0, 0, 0], fov: 50 },
    rung: "population",
  },
] as const;

/** Pose the rig drifts toward through the final chapter. */
export const OUTRO_POSE: CameraPose = {
  pos: [0, 2.2, 40],
  target: [0, 0, 0],
  fov: 52,
};

export const CHAPTER_COUNT = CHAPTERS.length;

/** Act name → the chapters inside it, in order. Used by the chapter rail. */
export const ACTS: readonly { name: string; chapters: readonly Chapter[] }[] =
  CHAPTERS.reduce<{ name: string; chapters: Chapter[] }[]>((acc, chapter) => {
    const last = acc[acc.length - 1];
    if (last && last.name === chapter.act) last.chapters.push(chapter);
    else acc.push({ name: chapter.act, chapters: [chapter] });
    return acc;
  }, []);

/** Index of the chapter at which each hierarchy rung has been introduced. */
export const RUNG_REVEALED_AT: Record<Rung, number> = RUNGS.reduce(
  (acc, rung) => {
    acc[rung] = CHAPTERS.findIndex((c) => c.rung === rung);
    return acc;
  },
  {} as Record<Rung, number>,
);
