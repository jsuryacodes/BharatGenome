/**
 * Self-check for the dependency-free PDF writer.
 *
 *   npm run check:pdf
 *
 * Node strips the types off report-pdf.ts on import, so this needs no build
 * step and no test framework. It asserts the things a PDF reader will not
 * forgive: the cross-reference offsets, the stream lengths, the page count,
 * and that nothing non-ASCII leaked in (the offsets assume one byte a char).
 */
import assert from "node:assert/strict";
import { reportPdf } from "../src/features/explore/report-pdf.ts";

/**
 * A fixture shaped exactly like an AnalyzeResponse. It is not genomic evidence:
 * every figure is invented to exercise the writer (wrapping, a missing side, a
 * page break), and it never reaches the app.
 */
const fixture = {
  query: { query: "rs1801133", kind: "rsid" },
  identity: {
    resolved_query: "rs1801133",
    kind: "rsid",
    gene_symbol: "MTHFR",
    rsid: "rs1801133",
    chromosome: "1",
    position: 11796321,
    reference_allele: "G",
    alternate_alleles: ["A"],
    assembly: "GRCh38",
    status: "ok",
    message: "Resolved against the configured annotation provider — coordinates are the provider's, not inferred.",
  },
  indian_population_data: [
    {
      provider_id: "csir-indigen",
      provider_label: "CSIR IndiGen",
      population_label: "Indian (IndiGen aggregate)",
      population_scope: "indian",
      dataset_version: "v1.2",
      sample_size: 1029,
      frequencies: [
        { allele: "G", frequency: 0.8712, allele_count: 1792, allele_number: 2058 },
        { allele: "A", frequency: 0.1288, allele_count: 266, allele_number: 2058 },
      ],
      status: "ok",
      message: null,
    },
  ],
  global_population_data: [
    {
      provider_id: "gnomad",
      provider_label: "gnomAD",
      population_label: "Global reference (gnomAD v4)",
      population_scope: "global",
      dataset_version: "v4.1",
      sample_size: 730947,
      frequencies: [
        { allele: "G", frequency: 0.6634, allele_count: 969_812, allele_number: 1_461_894 },
        { allele: "A", frequency: 0.3366, allele_count: 492_082, allele_number: 1_461_894 },
      ],
      status: "ok",
      message: null,
    },
  ],
  comparison: {
    status: "ok",
    summary:
      "The minor allele is substantially less common in the Indian aggregate than in the global reference. Both providers answered, so the difference is measured rather than inferred; it is an aggregate-to-aggregate comparison and says nothing about any individual or any specific Indian subpopulation.",
    allele_frequency_deltas: [
      { allele: "G", indian_frequency: 0.8712, global_frequency: 0.6634, absolute_difference: 0.2078, fold_change: 1.31, direction: "higher_in_indian" },
      { allele: "A", indian_frequency: 0.1288, global_frequency: 0.3366, absolute_difference: 0.2078, fold_change: 0.38, direction: "higher_in_global" },
      { allele: "T", indian_frequency: null, global_frequency: 0.0001, absolute_difference: null, fold_change: null, direction: "unknown" },
    ],
    coverage: {
      indian_data_available: true,
      global_data_available: true,
      comparable: true,
      indian_populations: [
        { label: "IndiGen (CSIR)", source: "IndiGen (CSIR-IGIB)", scope: "indian", sampled_in_india: true, frequency: 0.1288, sample_size: 1029, status: "ok", note: "1,029 genomes sampled in India" },
      ],
      global_populations: [
        { label: "South Asian diaspora (1000 Genomes)", source: "1000 Genomes (Ensembl)", scope: "diaspora", sampled_in_india: false, frequency: 0.1402, sample_size: null, status: "ok", note: "GIH, PJL, BEB, STU, ITU: none sampled in India" },
        { label: "1000 Genomes, all samples", source: "1000 Genomes (Ensembl)", scope: "global", sampled_in_india: false, frequency: 0.3366, sample_size: 2504, status: "ok", note: null },
        { label: "Non-Finnish European (gnomAD)", source: "gnomAD v4", scope: "continental", sampled_in_india: false, frequency: 0.3812, sample_size: null, status: "ok", note: null },
        { label: "East Asian (gnomAD)", source: "gnomAD v4", scope: "continental", sampled_in_india: false, frequency: null, sample_size: null, status: "no_data", note: "no frequency reported for this allele" },
      ],
      notes: [
        "IndiGen aggregates across Indian regions; regional structure is not resolved by a single figure.",
        "gnomAD v4 is ancestry-mixed and is not a substitute for a matched control cohort.",
      ],
    },
    evidence_assessment: {
      confidence: "moderate",
      rationale: [
        "Both sides reported a frequency for the same alleles.",
        "Indian sample size (n = 1,029) is small relative to the global reference.",
      ],
    },
  },
  evidence: [
    { kind: "observation", statement: "The A allele is roughly 2.6x less frequent in the Indian aggregate.", derived_from: ["csir-indigen", "gnomad"] },
    { kind: "caveat", statement: "Neither dataset was collected for clinical use; no clinical inference follows from this comparison.", derived_from: [] },
  ],
  literature: {
    provider_id: "europepmc",
    status: "ok",
    message: null,
    query: "rs1801133",
    items: [
      {
        id: "PMC1234567",
        source: "europepmc",
        title: "MTHFR C677T polymorphism across South Asian populations: a very long title used here specifically to exercise the word-wrapping path of the PDF writer",
        authors: ["Sharma R", "Iyer K", "Banerjee A", "Nair P", "Rao S"],
        journal: "Indian Journal of Human Genetics",
        year: 2019,
        url: "https://europepmc.org/article/PMC/PMC1234567",
        population_context: "South Asian",
        summary: "Reports allele frequencies for the C677T variant in several Indian cohorts.",
      },
    ],
  },
  provenance: {
    generated_at: "2026-09-19T08:30:00Z",
    sources: [
      { provider_id: "csir-indigen", label: "CSIR IndiGen", kind: "indian_population", dataset_version: "v1.2", accessed_at: "2026-09-19T08:30:00Z", url: null, configured: true },
      { provider_id: "gnomad", label: "gnomAD", kind: "global_reference", dataset_version: "v4.1", accessed_at: "2026-09-19T08:30:00Z", url: null, configured: true },
      { provider_id: "europepmc", label: "Europe PMC", kind: "literature", dataset_version: null, accessed_at: null, url: null, configured: true },
      { provider_id: "clinvar", label: "ClinVar", kind: "annotation", dataset_version: null, accessed_at: null, url: null, configured: false },
    ],
  },
  limitations: [
    { code: "aggregate_only", message: "Frequencies are population aggregates. They do not describe any individual." },
    { code: "no_clinical_claim", message: "Nothing here is a diagnosis, a risk score, or medical advice." },
  ],
};

function checkStructure(pdf, label) {
  assert.ok(pdf.startsWith("%PDF-1.4\n"), `${label}: header`);
  assert.ok(pdf.endsWith("%%EOF\n"), `${label}: trailer`);
  // The xref table uses string offsets as byte offsets — only valid if ASCII.
  assert.ok(!/[^\x00-\x7f]/.test(pdf), `${label}: non-ascii byte leaked in`);

  const startxref = Number(pdf.slice(pdf.lastIndexOf("startxref") + 9).trim().split("\n")[0]);
  assert.equal(pdf.slice(startxref, startxref + 4), "xref", `${label}: startxref points at the table`);

  const table = pdf.slice(startxref).split("\n");
  const size = Number(table[1].split(" ")[1]);
  for (let i = 1; i < size; i++) {
    const offset = Number(table[i + 2].slice(0, 10));
    assert.equal(
      pdf.slice(offset, offset + `${i} 0 obj`.length),
      `${i} 0 obj`,
      `${label}: xref entry ${i} points at object ${i}`,
    );
  }

  const count = Number(/\/Count (\d+)/.exec(pdf)[1]);
  const pages = pdf.match(/\/Type \/Page\b/g).length;
  assert.equal(pages, count, `${label}: /Count matches page objects`);

  let streams = 0;
  for (const [, len, body] of pdf.matchAll(/<< \/Length (\d+) >>\nstream\n([\s\S]*?)\nendstream/g)) {
    assert.equal(body.length, Number(len), `${label}: stream /Length is right`);
    // Every page carries the house chrome, and carries it under the body.
    assert.equal((body.match(/\bre S\b/g) ?? []).length, 2, `${label}: double frame`);
    assert.ok(/Tm \(BharatGenome\) Tj/.test(body), `${label}: watermark`);
    assert.ok(body.indexOf("(BharatGenome) Tj") < body.indexOf("Q\n"), `${label}: chrome is behind the body`);
    streams++;
  }
  assert.equal(streams, count, `${label}: one content stream a page`);
  return { size, count };
}

const filled = reportPdf(fixture);
const preview = reportPdf(null);

console.log("filled ", filled.filename, checkStructure(filled.pdf, "filled"), filled.pdf.length, "bytes");
console.log("preview", preview.filename, checkStructure(preview.pdf, "preview"), preview.pdf.length, "bytes");

assert.match(filled.filename, /^bharatgenome-rs1801133-\d{4}-\d{2}-\d{2}\.pdf$/);
assert.ok(filled.pdf.includes("MTHFR"), "gene symbol made it into the document");
assert.ok(!filled.pdf.includes("contains no genomic data"), "filled report is not the preview");
assert.ok(preview.pdf.includes("contains no genomic data"), "preview states it has no data");
assert.ok(!preview.pdf.includes("MTHFR"), "preview carries no query data");

// The population-context tables. Asserted by content, not just by "it did not
// throw": `coverageLines` falls back to a one-line "nothing reported" when the
// arrays are missing, so a contract change that quietly emptied them would
// otherwise still produce a structurally valid PDF and pass this check.
assert.ok(filled.pdf.includes("India-sampled cohorts"), "Indian coverage table");
assert.ok(filled.pdf.includes("Global and diaspora populations"), "global coverage table");
assert.ok(filled.pdf.includes("1000 Genomes, all samples"), "a global population is named");
assert.ok(filled.pdf.includes("South Asian diaspora"), "a diaspora cohort is labelled as one");
assert.ok(!filled.pdf.includes("No India-sampled cohort reported"),
  "the Indian table rendered rows rather than the empty fallback");

// A gene query: no single rsID or allele pair, so the report names the lead
// variant and carries the per-population profile the screen shows. Figures are
// invented for the writer, as above.
const gene = {
  ...fixture,
  query: { query: "CYP2C19", kind: "auto" },
  identity: {
    ...fixture.identity,
    resolved_query: "CYP2C19",
    kind: "gene",
    gene_symbol: "CYP2C19",
    gene_name: "cytochrome P450 family 2 subfamily C member 19",
    rsid: null,
    chromosome: "10",
    position: 94762536,
    end: 94922264,
    reference_allele: null,
    alternate_alleles: [],
    variant_count: 2210,
    lead_variant: {
      rsid: "rs4244285", chromosome: "10", position: 94781859,
      reference_allele: "G", alternate_allele: "A", consequence: "synonymous SNV",
      clinvar: "drug response", india_frequency: 0.3678, european_frequency: 0.1473,
      reason: "Largest India-vs-Europe gap among annotated variants",
    },
  },
  comparison: {
    ...fixture.comparison,
    reference_label: "European",
    allele_frequency_deltas: [{
      allele: "rs4244285 G>A", indian_frequency: 0.3678, global_frequency: 0.1473,
      absolute_difference: 0.2205, fold_change: 2.5, direction: "higher_in_indian",
      note: "synonymous SNV · p.P227P · ClinVar: drug response",
    }, {
      allele: "rs17878459 G>C", indian_frequency: 0.0044, global_frequency: 0.00003,
      absolute_difference: 0.0044, fold_change: null, direction: "higher_in_global",
      note: null,
    }],
  },
  allele_profile: {
    variant: "rs4244285 G>A",
    allele: "A",
    basis: "The A allele of the lead variant.",
    rows: [
      { population: "IndiGen (CSIR)", group: "india", source: "IndiGen", frequency: 0.3678,
        allele_count: 751, allele_number: 2042, status: "ok", note: null },
      { population: "GenomeIndia (GI-DB)", group: "india", source: "GI-DB", frequency: null,
        allele_count: null, allele_number: null, status: "error", note: "down" },
    ],
  },
};
const genePdf = reportPdf(gene);
console.log("gene   ", genePdf.filename, checkStructure(genePdf.pdf, "gene"), genePdf.pdf.length, "bytes");
for (const text of ["Lead variant", "rs4244285", "chr10:94,762,536-94,922,264",
                    "Higher in European", "0.003%", "IndiGen \\(CSIR\\)", "n/a"]) {
  assert.ok(genePdf.pdf.includes(text), `gene report includes ${text}`);
}
assert.ok(!/rsID\s+-/.test(genePdf.pdf), "a gene is not printed with a blank rsID");

console.log("report-pdf: OK");
