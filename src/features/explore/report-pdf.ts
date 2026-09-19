/**
 * The Explore report, written straight out as a PDF — no dependency.
 *
 * The report is text and small tables, so there is nothing to rasterise: the
 * document is emitted as PDF 1.4 using the base-14 fonts (Helvetica, Courier)
 * that every reader has built in. No font embedding, no canvas snapshot, no
 * client-side PDF library. Text stays selectable and a full report is a few KB.
 *
 * Everything on the page is put through `ascii()` first, which keeps the file
 * single-byte — the cross-reference table below depends on that, since it uses
 * string offsets as byte offsets.
 */

import type {
  AlleleProfile,
  AnalyzeResponse,
  GenomicIdentity,
  PopulationCoverage,
  PopulationEvidence,
  PopulationFrequency,
} from "@/lib/types";

/* ---------------------------------------------------------------- content */

/**
 * The seven blocks every Explore result is made of, in order.
 *
 * Shared by the on-screen structure preview and the PDF export so the two can
 * never drift apart. `bars` is purely the width of the skeleton placeholder
 * lines in the preview — it carries no meaning and no data.
 */
export const ANATOMY: { n: string; title: string; note: string; bars: number[] }[] = [
  {
    n: "01",
    title: "Identity",
    note: "What the query resolved to: gene, rsID, chromosome position, reference and alternate alleles, assembly. Unresolvable queries say so instead of guessing coordinates.",
    bars: [62, 40, 78],
  },
  {
    n: "02",
    title: "Population context",
    note: "Which populations the figures describe, and which are absent. Availability of Indian and global evidence is stated separately before anything is compared.",
    bars: [50, 70],
  },
  {
    n: "03",
    title: "Indian vs global evidence",
    note: "Each provider's own allele frequencies, sample size, and dataset version, side by side. One side missing means one side is shown as missing.",
    bars: [84, 84],
  },
  {
    n: "04",
    title: "Frequency difference",
    note: "Per-allele absolute difference, fold change, and direction — computed only when both sides supplied a value. Never imputed from one population.",
    bars: [72, 55, 45],
  },
  {
    n: "05",
    title: "Research interpretation",
    note: "A plain-language reading with an explicit confidence level and the rationale behind it. Observations and caveats are labelled separately.",
    bars: [90, 66],
  },
  {
    n: "06",
    title: "Literature",
    note: "Papers returned by a configured literature provider, with identifiers and the population context they matched on. Citations are never generated.",
    bars: [76, 58, 68],
  },
  {
    n: "07",
    title: "Provenance & limits",
    note: "Every source consulted, whether it was configured, whether it answered, and what the result cannot tell you. Timestamped at request time.",
    bars: [60, 48],
  },
];

/* ------------------------------------------------------------------ paper */

const PAGE_W = 595.28; // A4
const PAGE_H = 841.89;
const MARGIN = 54;
const LINE_W = PAGE_W - MARGIN * 2;
const FLOOR = MARGIN + 18; // last baseline before a page break

type TextStyle = "title" | "h2" | "h3" | "body" | "muted" | "mono" | "monoHead";
export type Line =
  | { style: TextStyle; text: string }
  | { style: "gap" }
  | { style: "rule" };

/** F1 Helvetica, F2 Helvetica-Bold, F3 Courier. `gray` is the fill level. */
const FONT: Record<TextStyle, { f: "F1" | "F2" | "F3"; size: number; lead: number; gray: number }> = {
  title: { f: "F2", size: 16, lead: 21, gray: 0 },
  h2: { f: "F2", size: 11.5, lead: 16, gray: 0 },
  h3: { f: "F2", size: 9.5, lead: 13, gray: 0 },
  body: { f: "F1", size: 9.5, lead: 13, gray: 0.12 },
  muted: { f: "F1", size: 8.5, lead: 12, gray: 0.42 },
  mono: { f: "F3", size: 8.5, lead: 11.5, gray: 0.12 },
  monoHead: { f: "F3", size: 8.5, lead: 11.5, gray: 0.45 },
};

const TRANSLIT: Record<string, string> = {
  "—": "-", "–": "-", "·": "-", "→": "->", "×": "x",
  "≈": "~", "…": "...", "“": '"', "”": '"', "‘": "'",
  "’": "'", "≥": ">=", "≤": "<=",
  "\u00a0": " ", // non-breaking space
};

/** Base-14 fonts are Latin-1; drop to plain ASCII so the file stays 1 byte/char. */
function ascii(s: string): string {
  return s.replace(/[^\x20-\x7e]/g, (c) => TRANSLIT[c] ?? "");
}

function esc(s: string): string {
  return s.replace(/\\/g, "\\\\").replace(/\(/g, "\\(").replace(/\)/g, "\\)");
}

/**
 * Approximate advance width, in ems.
 *
 * Courier is exact. Helvetica is bucketed rather than carried as a full metrics
 * table — the buckets round up, so lines wrap slightly early instead of
 * overflowing the margin, which is the failure mode that matters.
 */
function charEm(c: string): number {
  if (" .,:;'!|ijlt()[]".includes(c)) return 0.3;
  if ("mwMW@".includes(c)) return 0.86;
  if (c >= "A" && c <= "Z") return 0.72;
  return 0.55;
}

function width(text: string, style: TextStyle): number {
  const { f, size } = FONT[style];
  if (f === "F3") return text.length * 0.6 * size;
  const em = [...text].reduce((sum, c) => sum + charEm(c), 0);
  return em * size * (f === "F2" ? 1.06 : 1);
}

function wrap(text: string, style: TextStyle): string[] {
  const words = ascii(text).split(" ").flatMap((word) => {
    const w = width(word, style);
    if (w <= LINE_W) return [word];
    // A single unbreakable token (a long URL, an odd identifier): hard-chop it.
    const per = Math.max(1, Math.floor(word.length * (LINE_W / w)));
    return word.match(new RegExp(`.{1,${per}}`, "g")) ?? [word];
  });

  const out: string[] = [];
  let line = "";
  for (const word of words) {
    const next = line ? `${line} ${word}` : word;
    if (!line || width(next, style) <= LINE_W) line = next;
    else {
      out.push(line);
      line = word;
    }
  }
  out.push(line);
  return out;
}

/* ------------------------------------------------------------------ writer */

function paginate(lines: Line[]): string[] {
  const pages: string[] = [];
  let ops: string[] = [];
  let y = PAGE_H - MARGIN;

  const breakPage = () => {
    pages.push(ops.join("\n"));
    ops = [];
    y = PAGE_H - MARGIN;
  };

  for (const line of lines) {
    if (line.style === "gap") {
      y -= 6;
      continue;
    }
    if (line.style === "rule") {
      if (y - 14 < FLOOR) breakPage();
      y -= 6;
      ops.push(`0.82 G 0.6 w ${MARGIN} ${y.toFixed(2)} m ${(PAGE_W - MARGIN).toFixed(2)} ${y.toFixed(2)} l S`);
      y -= 9;
      continue;
    }
    const { f, size, lead, gray } = FONT[line.style];
    for (const segment of wrap(line.text, line.style)) {
      if (y - lead < FLOOR) breakPage();
      y -= lead;
      ops.push(`BT ${gray} g /${f} ${size} Tf ${MARGIN} ${y.toFixed(2)} Td (${esc(segment)}) Tj ET`);
    }
  }
  pages.push(ops.join("\n"));
  return pages;
}

/** Assembles the objects, xref table and trailer. Returns pure-ASCII text. */
function serialize(pages: string[], title: string): string {
  const objects: string[] = [];
  const FIRST_PAGE_OBJ = 7; // 1 catalog, 2 pages, 3-5 fonts, 6 info

  objects.push("<< /Type /Catalog /Pages 2 0 R >>");
  objects.push(
    `<< /Type /Pages /Kids [ ${pages
      .map((_, i) => `${FIRST_PAGE_OBJ + i * 2 + 1} 0 R`)
      .join(" ")} ] /Count ${pages.length} >>`,
  );
  for (const base of ["Helvetica", "Helvetica-Bold", "Courier"]) {
    objects.push(
      `<< /Type /Font /Subtype /Type1 /BaseFont /${base} /Encoding /WinAnsiEncoding >>`,
    );
  }
  objects.push(`<< /Title (${esc(ascii(title))}) /Producer (BharatGenome) >>`);

  pages.forEach((content, i) => {
    objects.push(`<< /Length ${content.length} >>\nstream\n${content}\nendstream`);
    objects.push(
      `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${PAGE_W} ${PAGE_H}] ` +
        `/Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R >> >> ` +
        `/Contents ${FIRST_PAGE_OBJ + i * 2} 0 R >>`,
    );
  });

  let pdf = "%PDF-1.4\n";
  const offsets = objects.map((body, i) => {
    const at = pdf.length;
    pdf += `${i + 1} 0 obj\n${body}\nendobj\n`;
    return at;
  });

  const startxref = pdf.length;
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  pdf += offsets.map((o) => `${String(o).padStart(10, "0")} 00000 n \n`).join("");
  pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R /Info 6 0 R >>\n`;
  pdf += `startxref\n${startxref}\n%%EOF\n`;
  return pdf;
}

/* ------------------------------------------------------------- page chrome */

const BRAND = "BharatGenome";
const MARK_SIZE = 52;
const MARK_GRAY = 0.9; // light enough to read body text straight through
const BORDER = 24; // frame inset from the trim edge — outside the footer at 44

/**
 * The frame and watermark every BharatGenome PDF carries, on every page, so a
 * page printed or forwarded on its own is still recognisably ours.
 *
 * Emitted before the page body and wrapped in q/Q: the mark sits under the
 * text, and the graphics state is handed back exactly as the body expects it.
 */
function chrome(): string {
  const inner = BORDER + 4.5;
  const rect = (i: number) =>
    `${i} ${i} ${(PAGE_W - i * 2).toFixed(2)} ${(PAGE_H - i * 2).toFixed(2)} re S`;

  const w = [...BRAND].reduce((sum, c) => sum + charEm(c), 0) * 1.06 * MARK_SIZE;
  const d = Math.SQRT1_2; // cos 45deg === sin 45deg
  const cap = MARK_SIZE * 0.72;
  // Rotate 45deg about the page centre, then step back half the string along
  // the baseline and half the cap height along its normal, so the mark is
  // centred on the page rather than starting there.
  const tx = PAGE_W / 2 - (w / 2 - cap / 2) * d;
  const ty = PAGE_H / 2 - (w / 2 + cap / 2) * d;

  return [
    "q",
    `0.72 G 0.9 w ${rect(BORDER)}`,
    `0.88 G 0.4 w ${rect(inner)}`,
    `BT ${MARK_GRAY} g /F2 ${MARK_SIZE} Tf ` +
      `${d.toFixed(4)} ${d.toFixed(4)} -${d.toFixed(4)} ${d.toFixed(4)} ` +
      `${tx.toFixed(2)} ${ty.toFixed(2)} Tm (${BRAND}) Tj ET`,
    "Q",
  ].join("\n");
}

/** Renders a report to PDF bytes (as a single-byte-per-char string). */
export function renderPdf(lines: Line[], title: string): string {
  const pages = paginate(lines);
  const frame = chrome();
  const stamped = pages.map(
    (content, i) =>
      `${frame}\n${content}\nBT 0.55 g /F1 7.5 Tf ${MARGIN} ${(MARGIN - 10).toFixed(2)} Td ` +
      `(${esc(ascii(title))} - page ${i + 1} of ${pages.length}) Tj ET`,
  );
  return serialize(stamped, title);
}

/* ------------------------------------------------------------ the report */

const gap: Line = { style: "gap" };
const rule: Line = { style: "rule" };
const t = (style: TextStyle, text: string): Line => ({ style, text });
const block = (n: string, title: string): Line => t("h2", `${n}  ${title}`);
const field = (label: string, value: string): Line =>
  t("mono", `${label.padEnd(20)}  ${value}`);
const bullet = (text: string): Line => t("body", `-  ${text}`);
const row = (cells: string[], widths: number[], head = false): Line =>
  t(head ? "monoHead" : "mono", cells.map((c, i) => c.padEnd(widths[i])).join("").trimEnd());

/** Enough decimals that a small real frequency never prints as "0.0%". */
const pct = (v: number | null) => {
  if (v === null) return "-";
  const p = v * 100;
  if (p === 0) return "0%";
  if (p < 0.1) return `${p.toFixed(3)}%`;
  if (p < 1) return `${p.toFixed(2)}%`;
  return `${p.toFixed(1)}%`;
};
const num = (v: number | null) => (v === null ? "-" : v.toLocaleString("en-US"));

const DIRECTION: Record<string, string> = {
  higher_in_indian: "Higher in Indian",
  higher_in_global: "Higher in global",
  similar: "Similar",
  unknown: "Not comparable",
};

const RESEARCH_ONLY = "Research use only. This is not a clinical or diagnostic report.";
const DISCLAIMER =
  `${RESEARCH_ONLY} Every figure below was reported by a configured provider and is ` +
  "reproduced unchanged; nothing is estimated, imputed, or filled in when a provider " +
  "returned nothing.";

function evidenceLines(evidence: PopulationEvidence[], fallback: string): Line[] {
  if (evidence.length === 0) return [t("muted", fallback)];
  return evidence.flatMap((e): Line[] => [
    t("h3", `${e.population_label} - ${e.provider_label}`),
    field("Status", e.status.replace(/_/g, " ")),
    field("Dataset version", e.dataset_version ?? "not reported"),
    field("Sample size", e.sample_size === null ? "not reported" : num(e.sample_size)),
    ...(e.frequencies.length > 0
      ? [
          gap,
          row(["ALLELE", "FREQUENCY", "ALLELE COUNT", "ALLELE NUMBER"], [12, 14, 16, 16], true),
          ...e.frequencies.map((f) =>
            row(
              [f.allele, pct(f.frequency), num(f.allele_count), num(f.allele_number)],
              [12, 14, 16, 16],
            ),
          ),
        ]
      : [t("muted", e.message ?? "No allele frequencies available.")]),
    gap,
  ]);
}

/** Identity fields. A gene has no single rsID or allele pair, so -- as on
 * screen -- it reports its span and the lead variant instead of dashes. */
function identityLines(identity: GenomicIdentity): Line[] {
  const lead = identity.lead_variant;
  if (identity.kind === "gene" || identity.kind === "region") {
    return [
      field("Gene", identity.gene_symbol ?? "-"),
      ...(identity.gene_name ? [field("Gene name", identity.gene_name)] : []),
      field(
        "Location",
        identity.chromosome && identity.position
          ? `chr${identity.chromosome}:${num(identity.position)}` +
              (identity.end ? `-${num(identity.end)}` : "")
          : "-",
      ),
      field("Assembly", identity.assembly ?? "-"),
      ...(identity.variant_count !== null
        ? [field("Variants in gene", num(identity.variant_count))]
        : []),
      field("Lead variant", lead?.rsid ?? "-"),
      field(
        "Lead alleles",
        lead?.reference_allele && lead.alternate_allele
          ? `${lead.reference_allele} -> ${lead.alternate_allele}  ` +
              `(India ${pct(lead.india_frequency)}, Europe ${pct(lead.european_frequency)})`
          : "-",
      ),
      ...(lead ? [gap, t("body", `Why this lead variant: ${lead.reason}.`)] : []),
    ];
  }
  return [
    field("Gene", identity.gene_symbol ?? "-"),
    field("rsID", identity.rsid ?? "-"),
    field(
      "Position",
      identity.chromosome && identity.position
        ? `${identity.chromosome}:${num(identity.position)}`
        : "-",
    ),
    field("Assembly", identity.assembly ?? "-"),
    field(
      "Alleles (ref -> alt)",
      identity.reference_allele
        ? `${identity.reference_allele} -> ${identity.alternate_alleles.join(", ") || "-"}`
        : "-",
    ),
  ];
}

const GROUP_LABEL: Record<PopulationFrequency["group"], string> = {
  india: "Sampled in India",
  diaspora: "South Asian diaspora",
  global: "Global aggregate",
  continental: "Continental group",
};

/** The on-screen population chart, as a table: same rows, same order. */
function profileLines(profile: AlleleProfile | null): Line[] {
  if (!profile) return [];
  const w = [36, 22, 11, 20]; // 89 Courier columns fit the text width
  return [
    t("h3", `The ${profile.allele} allele of ${profile.variant}, by population`),
    t("muted", profile.basis),
    gap,
    row(["POPULATION", "GROUP", "FREQUENCY", "ALLELE COUNT"], w, true),
    ...profile.rows.map((r) =>
      row(
        [
          r.population,
          GROUP_LABEL[r.group],
          r.frequency === null ? "n/a" : pct(r.frequency),
          r.allele_count !== null && r.allele_number
            ? `${num(r.allele_count)} / ${num(r.allele_number)}`
            : "-",
        ],
        w,
      ),
    ),
    gap,
  ];
}

const COVERAGE_SCOPE: Record<PopulationCoverage["scope"], string> = {
  indian: "Sampled in India",
  diaspora: "South Asian diaspora",
  global: "Cohort-wide",
  continental: "Continental group",
};

/**
 * The populations behind one side of the comparison, as a table.
 *
 * `pops` is optional because the export runs against whatever the API actually
 * returned: a deployed backend one version behind the frontend sends a
 * `coverage` without these arrays, and losing the whole PDF over one missing
 * section is a worse failure than printing that section as empty.
 */
function coverageLines(
  heading: string,
  pops: PopulationCoverage[] | undefined,
  fallback: string,
): Line[] {
  if (!pops?.length) return [t("h3", heading), t("muted", fallback), gap];
  const w = [36, 22, 11, 20];
  return [
    t("h3", heading),
    row(["POPULATION", "SCOPE", "FREQUENCY", "SOURCE"], w, true),
    ...pops.map((p) =>
      row(
        [
          p.label,
          COVERAGE_SCOPE[p.scope],
          p.status === "ok" && p.frequency !== null ? pct(p.frequency) : "n/a",
          p.source,
        ],
        w,
      ),
    ),
    gap,
  ];
}

/** The filled report. Mirrors the seven on-screen blocks, in the same order. */
function resultLines(result: AnalyzeResponse): Line[] {
  const { identity, comparison, literature, provenance, limitations } = result;
  const reference = comparison.reference_label ?? "Global";
  // Gene rows are named "rs4244285 G>A", wider than a bare allele.
  const nameW = Math.max(
    10,
    ...comparison.allele_frequency_deltas.map((d) => d.allele.length + 2),
  );
  const deltaW = [nameW, 10, 11, 12, 9, 20];

  return [
    t("title", "BharatGenome - genomic evidence report"),
    t("muted", `Query: ${result.query.query}  (${result.query.kind ?? "auto"})`),
    t("muted", `Generated ${new Date(provenance.generated_at).toLocaleString()}`),
    gap,
    t("muted", DISCLAIMER),
    rule,

    block("01", "Identity"),
    field("Resolved query", identity.resolved_query),
    field("Interpreted as", identity.kind),
    field("Status", identity.status.replace(/_/g, " ")),
    ...identityLines(identity),
    ...(identity.message ? [gap, t("body", identity.message)] : []),
    rule,

    block("02", "Population context"),
    field("Indian evidence", comparison.coverage.indian_data_available ? "Available" : "Missing"),
    field("Global evidence", comparison.coverage.global_data_available ? "Available" : "Missing"),
    field("Comparable", comparison.coverage.comparable ? "Yes - both sides present" : "No"),
    gap,
    ...coverageLines(
      "India-sampled cohorts",
      comparison.coverage.indian_populations,
      "No India-sampled cohort reported this allele.",
    ),
    ...coverageLines(
      "Global and diaspora populations",
      comparison.coverage.global_populations,
      "No global population reported this allele.",
    ),
    t(
      "body",
      "A frequency only describes the population it was measured in. Indian population " +
        "structure is deep and regional, so a single aggregate Indian figure is itself a " +
        "simplification - a closer starting point than a global average, not a substitute " +
        "for cohort-level work.",
    ),
    rule,

    block("03", "Indian vs global evidence"),
    ...evidenceLines(result.indian_population_data, "No Indian population provider is registered."),
    ...evidenceLines(result.global_population_data, "No global reference provider is registered."),
    ...profileLines(result.allele_profile ?? null),
    rule,

    block("04", "Frequency difference"),
    ...(comparison.allele_frequency_deltas.length > 0
      ? [
          row(
            [
              reference === "European" ? "VARIANT" : "ALLELE",
              "INDIAN",
              reference.toUpperCase(),
              "DIFFERENCE",
              "FOLD",
              "DIRECTION",
            ],
            deltaW,
            true,
          ),
          ...comparison.allele_frequency_deltas.flatMap((d) => [
            row(
              [
                d.allele,
                pct(d.indian_frequency),
                pct(d.global_frequency),
                pct(d.absolute_difference),
                d.fold_change === null ? "-" : `${d.fold_change.toFixed(2)}x`,
                d.direction === "higher_in_global" && reference !== "Global"
                  ? `Higher in ${reference}`
                  : (DIRECTION[d.direction] ?? d.direction),
              ],
              deltaW,
            ),
            ...(d.note ? [t("muted", `   ${d.note}`)] : []),
          ]),
          gap,
          t("muted", "A dash means one side supplied nothing, so no difference exists to report."),
        ]
      : [t("muted", "No allele-level difference could be computed.")]),
    ...(comparison.coverage.notes.length > 0
      ? [gap, t("h3", "Data availability"), ...comparison.coverage.notes.map(bullet)]
      : []),
    rule,

    block("05", "Research interpretation"),
    t("body", comparison.summary),
    gap,
    field("Confidence", comparison.evidence_assessment.confidence),
    ...comparison.evidence_assessment.rationale.map(bullet),
    ...(result.evidence.length > 0
      ? [
          gap,
          ...result.evidence.map((e) =>
            t("body", `[${e.kind.replace(/_/g, " ")}]  ${e.statement}`),
          ),
        ]
      : []),
    rule,

    block("06", "Literature"),
    ...(literature.items.length > 0
      ? literature.items.flatMap((item): Line[] => [
          t("h3", item.title),
          t(
            "muted",
            [item.authors.slice(0, 4).join(", "), item.journal, item.year]
              .filter(Boolean)
              .join(" - "),
          ),
          ...(item.summary ? [t("body", item.summary)] : []),
          t(
            "muted",
            `${item.source.toUpperCase()} ${item.id}` +
              (item.population_context ? ` - matched on: ${item.population_context}` : "") +
              (item.url ? ` - ${item.url}` : ""),
          ),
          gap,
        ])
      : [
          t(
            "muted",
            literature.message ??
              "No papers to show. BharatGenome lists only records a configured literature provider returned.",
          ),
        ]),
    rule,

    block("07", "Provenance & limits"),
    t("h3", "Sources consulted"),
    row(["SOURCE", "KIND", "VERSION", "CONFIGURED"], [30, 22, 18, 12], true),
    ...provenance.sources.map((s) =>
      row(
        [
          s.label,
          s.kind.replace(/_/g, " "),
          s.dataset_version ?? "-",
          s.configured ? "yes" : "no",
        ],
        [30, 22, 18, 12],
      ),
    ),
    ...(limitations.length > 0
      ? [
          gap,
          t("h3", "What this result cannot tell you"),
          ...limitations.flatMap((l): Line[] => [
            t("body", `${l.code.replace(/_/g, " ")}: ${l.message}`),
          ]),
        ]
      : []),
  ];
}

/** The pre-search export: the shape of a result, explicitly carrying no data. */
function anatomyLines(): Line[] {
  return [
    t("title", "BharatGenome - anatomy of a result"),
    t("muted", `Generated ${new Date().toLocaleString()}`),
    gap,
    t(
      "body",
      "This document contains no genomic data. It describes the structure every " +
        "BharatGenome result takes: seven blocks, always in this order, each one either " +
        "filled by a configured provider or explicitly marked unavailable. Run a query to " +
        "export the same seven blocks filled in.",
    ),
    gap,
    t("muted", RESEARCH_ONLY),
    rule,
    ...ANATOMY.flatMap((b): Line[] => [block(b.n, b.title), t("body", b.note), gap]),
  ];
}

function slug(s: string): string {
  return ascii(s).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "query";
}

export function reportPdf(result: AnalyzeResponse | null): { pdf: string; filename: string } {
  const day = new Date().toISOString().slice(0, 10);
  const title = result
    ? `BharatGenome report - ${ascii(result.identity.resolved_query)}`
    : "BharatGenome - anatomy of a result";
  const lines = result ? resultLines(result) : anatomyLines();
  const filename = result
    ? `bharatgenome-${slug(result.identity.resolved_query)}-${day}.pdf`
    : `bharatgenome-result-structure-${day}.pdf`;
  return { pdf: renderPdf(lines, title), filename };
}

/** Builds the report and hands it to the browser as a .pdf download. */
export function downloadReportPdf(result: AnalyzeResponse | null): void {
  const { pdf, filename } = reportPdf(result);
  // Pure ASCII, so the UTF-8 encoding a Blob applies is byte-for-byte the string.
  const url = URL.createObjectURL(new Blob([pdf], { type: "application/pdf" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
