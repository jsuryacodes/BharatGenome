import type { ReactNode } from "react";
import { Badge, Callout, Card, Stat } from "@/components/ui";
import { LiteratureList } from "@/features/literature/literature-list";
import { ComparisonPanel } from "@/features/population-comparison/comparison-panel";
import type {
  AnalyzeResponse,
  CoverageComparison,
  EvidenceAssessment,
  GenomicIdentity,
  PopulationCoverage,
} from "@/lib/types";
import { ReportPanel } from "./report-panel";
import { StatusBadge } from "./status";

function Section({
  index,
  title,
  lead,
  children,
}: {
  index: number;
  title: string;
  lead?: string;
  children: ReactNode;
}) {
  return (
    <section className="scroll-mt-20 border-t border-border pt-8 first:border-0 first:pt-0">
      <div className="mb-4 flex items-start gap-3 sm:gap-4">
        <span className="mt-1 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-accent/25 bg-accent-soft font-mono text-[11px] font-semibold tabular-nums text-accent">
          {String(index).padStart(2, "0")}
        </span>
        <div className="min-w-0">
          <h3 className="text-lg font-semibold tracking-tight sm:text-xl">
            {title}
          </h3>
          {lead && (
            <p className="mt-1 text-sm leading-relaxed text-muted">{lead}</p>
          )}
        </div>
      </div>
      {children}
    </section>
  );
}

const CONFIDENCE_LABEL = {
  unknown: "Unknown",
  low: "Low",
  moderate: "Moderate",
  high: "High",
} as const;

const CONFIDENCE_STEP = {
  unknown: 0,
  low: 1,
  moderate: 2,
  high: 3,
} as const;

/** Segmented meter: colour is decorative, the label carries the meaning. */
function ConfidenceMeter({ assessment }: { assessment: EvidenceAssessment }) {
  const level = assessment.confidence;
  const filled = CONFIDENCE_STEP[level];
  return (
    <div className="flex flex-wrap items-center gap-3">
      <span className="text-xs font-medium uppercase tracking-wide text-muted">
        Confidence
      </span>
      <Badge tone={level === "unknown" ? "warn" : level === "high" ? "indian" : "neutral"}>
        {CONFIDENCE_LABEL[level]}
      </Badge>
      <span
        role="meter"
        aria-valuemin={0}
        aria-valuemax={3}
        aria-valuenow={filled}
        aria-valuetext={`${CONFIDENCE_LABEL[level]} confidence`}
        className="flex gap-1"
      >
        {[0, 1, 2].map((i) => (
          <span
            key={i}
            aria-hidden
            className={`h-1.5 w-8 rounded-full ${
              i < filled ? "bg-accent" : "bg-border"
            }`}
          />
        ))}
      </span>
    </div>
  );
}

function pct(value: number | null) {
  return value === null ? "n/a" : `${(value * 100).toFixed(1)}%`;
}

const SCOPE_LABEL: Record<PopulationCoverage["scope"], string> = {
  indian: "sampled in India",
  diaspora: "diaspora proxy",
  global: "cohort-wide",
  continental: "continental group",
};

/**
 * One population row in the population-context panel.
 *
 * The frequency is the point of the row, so it is the thing that reads
 * largest; where a population was named but reported nothing, the cell says
 * why instead of showing a zero nobody measured.
 */
function PopulationRow({ pop }: { pop: PopulationCoverage }) {
  const answered = pop.status === "ok" && pop.frequency !== null;
  return (
    <li className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b border-border py-2 last:border-0 last:pb-0">
      <span className="min-w-0">
        <span className="text-sm font-medium">{pop.label}</span>
        <span className="block text-xs text-muted">
          {pop.source} · {SCOPE_LABEL[pop.scope]}
          {pop.sample_size !== null &&
            ` · ${pop.sample_size.toLocaleString()} genomes`}
        </span>
      </span>
      {answered ? (
        <span className="font-mono text-sm font-semibold tabular-nums">
          {pct(pop.frequency)}
        </span>
      ) : (
        <Badge tone="warn">
          {pop.status === "no_data" ? "not reported" : "no data"}
        </Badge>
      )}
    </li>
  );
}

/**
 * Which populations each side of the comparison actually rests on.
 *
 * The panel used to be three yes/no cells. They were accurate and nearly
 * useless: "Comparable — No" told a reader that something was missing without
 * ever saying what, and a reader who wanted to know which Indian cohort or
 * which world region was behind a number had nowhere to look. The verdict
 * stays, because it is the honest headline, but the cohorts and regions behind
 * it are now named underneath it.
 */
function PopulationContext({ coverage }: { coverage: CoverageComparison }) {
  const indian = coverage.indian_populations;
  const global = coverage.global_populations;
  const diaspora = global.filter((p) => p.scope === "diaspora");
  const rest = global.filter((p) => p.scope !== "diaspora");

  return (
    <Card>
      <div className="grid gap-3 sm:grid-cols-3">
        <Stat
          label="Indian evidence"
          value={coverage.indian_data_available ? "Available" : "Missing"}
          hint={
            indian.length
              ? `${indian.length} India-sampled ${indian.length === 1 ? "cohort" : "cohorts"}`
              : "no India-sampled cohort answered"
          }
        />
        <Stat
          label="Global evidence"
          value={coverage.global_data_available ? "Available" : "Missing"}
          hint={
            global.length
              ? `${global.length} ${global.length === 1 ? "population" : "populations"}, ${diaspora.length} diaspora`
              : "no global population answered"
          }
        />
        <Stat
          label="Comparable"
          value={coverage.comparable ? "Yes" : "No"}
          hint="both sides present, same allele"
        />
      </div>

      {(indian.length > 0 || global.length > 0) && (
        <div className="mt-5 grid gap-5 border-t border-border pt-5 md:grid-cols-2">
          <div>
            <h4 className="flex items-center gap-2 text-sm font-semibold">
              India
              <Badge tone="indian">sampled in India</Badge>
            </h4>
            {indian.length > 0 ? (
              <ul className="mt-2">
                {indian.map((p) => (
                  <PopulationRow key={`${p.source}-${p.label}`} pop={p} />
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-sm text-muted">
                No India-sampled cohort reported this allele.
              </p>
            )}
            {diaspora.length > 0 && (
              <>
                <p className="mt-4 text-xs font-medium uppercase tracking-wide text-muted">
                  South Asian, sampled elsewhere
                </p>
                <ul className="mt-1">
                  {diaspora.map((p) => (
                    <PopulationRow key={`${p.source}-${p.label}`} pop={p} />
                  ))}
                </ul>
                <p className="mt-2 text-xs leading-relaxed text-muted">
                  These are the cohorts global panels label &ldquo;South
                  Asian&rdquo;. None was sampled inside India, so they are a
                  proxy — shown here precisely so the distance between the two
                  is visible rather than assumed away.
                </p>
              </>
            )}
          </div>
          <div>
            <h4 className="text-sm font-semibold">Global reference</h4>
            {rest.length > 0 ? (
              <ul className="mt-2">
                {rest.map((p) => (
                  <PopulationRow key={`${p.source}-${p.label}`} pop={p} />
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-sm text-muted">
                No global or continental population reported this allele.
              </p>
            )}
          </div>
        </div>
      )}

      <p className="mt-4 border-t border-border pt-4 text-sm leading-relaxed text-muted">
        A frequency only describes the population it was measured in. Indian
        population structure is deep and regional, so a single aggregate Indian
        figure is itself a simplification — it is a much closer starting point
        than a global average, not a substitute for cohort-level work.
      </p>
    </Card>
  );
}

/**
 * The four identity figures. A single variant has one rsID and one allele
 * pair; a gene has neither, so its card names the lead variant -- the one the
 * comparison below opens with -- instead of leaving those cells blank.
 */
function IdentityStats({ identity }: { identity: GenomicIdentity }) {
  const gene = (
    <Stat
      label="Gene"
      value={identity.gene_symbol ?? "—"}
      hint={identity.gene_name ?? undefined}
    />
  );
  const lead = identity.lead_variant;

  if (identity.kind === "gene" || identity.kind === "region") {
    const span =
      identity.chromosome && identity.position
        ? `chr${identity.chromosome}:${identity.position.toLocaleString()}${
            identity.end ? `–${identity.end.toLocaleString()}` : ""
          }`
        : "—";
    const length =
      identity.position && identity.end
        ? `${((identity.end - identity.position + 1) / 1000).toFixed(1)} kb`
        : null;
    return (
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {gene}
        <Stat
          label="Lead variant"
          value={lead?.rsid ?? "—"}
          hint={
            lead
              ? "headline variant, see below"
              : "no variant with both frequencies"
          }
        />
        <Stat
          label="Location"
          value={<span className="text-base sm:text-lg">{span}</span>}
          hint={[identity.assembly, length].filter(Boolean).join(" · ") || undefined}
        />
        <Stat
          label="Lead alleles"
          value={
            lead?.reference_allele && lead.alternate_allele
              ? `${lead.reference_allele} → ${lead.alternate_allele}`
              : "—"
          }
          hint={
            lead
              ? `India ${pct(lead.india_frequency)} · Europe ${pct(lead.european_frequency)}`
              : undefined
          }
        />
      </div>
    );
  }

  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      {gene}
      <Stat
        label="rsID"
        value={identity.rsid ?? "—"}
        hint={identity.rsid ? undefined : "no rsID in dbSNP for this variant"}
      />
      <Stat
        label="Position"
        value={
          identity.chromosome && identity.position
            ? `${identity.chromosome}:${identity.position.toLocaleString()}`
            : "—"
        }
        hint={identity.assembly ?? undefined}
      />
      <Stat
        label="Alleles"
        value={
          identity.reference_allele
            ? `${identity.reference_allele} → ${identity.alternate_alleles.join(", ") || "—"}`
            : "—"
        }
        hint="reference → alternate"
      />
    </div>
  );
}

export function ResultView({ result }: { result: AnalyzeResponse }) {
  const { identity, comparison, literature, provenance, limitations } = result;

  return (
    <ReportPanel
      title="Anatomy of this result"
      lead={`The same seven blocks, filled in for ${identity.resolved_query}. Anything a provider did not answer is marked unavailable, never estimated.`}
      badge={<StatusBadge status={identity.status} />}
      result={result}
    >
      <div className="space-y-10">
        {/* 1 — identity */}
        <Section
          index={1}
          title="Variant / gene identity"
          lead="What BharatGenome understood your query to refer to."
        >
          <Card>
            <div className="mb-5 flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
              <div className="flex min-w-0 flex-wrap items-center gap-2">
                <span className="break-all font-mono text-xl font-semibold tracking-tight">
                  {identity.resolved_query}
                </span>
                <Badge>{identity.kind}</Badge>
              </div>
              <StatusBadge status={identity.status} />
            </div>
            <IdentityStats identity={identity} />
            {identity.lead_variant && (
              <p className="mt-4 border-t border-border pt-4 text-sm leading-relaxed">
                <span className="font-medium">Why this lead variant: </span>
                <span className="text-muted">
                  {identity.lead_variant.reason}.
                  {identity.variant_count !== null &&
                    ` The Indian catalogue holds ${identity.variant_count.toLocaleString()} variants inside the gene; the table below ranks them.`}
                </span>
              </p>
            )}
            {identity.message && (
              <p className="mt-4 border-t border-border pt-4 text-sm leading-relaxed text-muted">
                {identity.message}
              </p>
            )}
          </Card>
        </Section>

        {/* 2 — population context */}
        <Section
          index={2}
          title="Population context"
          lead="Which groups of people the numbers below describe, and which do not appear at all."
        >
          <PopulationContext coverage={comparison.coverage} />
        </Section>

        {/* 3, 4, 5, 6 — the comparison itself */}
        <Section
          index={3}
          title="Indian vs global evidence, side by side"
          lead="Each population's allele frequencies, then the difference between them."
        >
          <ComparisonPanel
            indian={result.indian_population_data}
            global={result.global_population_data}
            comparison={comparison}
            profile={result.allele_profile}
          />
        </Section>

        {/* 7 — interpretation */}
        <Section
          index={4}
          title="Research interpretation"
          lead="What the comparison does and does not let you conclude."
        >
          <Card>
            <p className="text-[15px] leading-relaxed">{comparison.summary}</p>
            <div className="mt-5 border-t border-border pt-4">
              <ConfidenceMeter assessment={comparison.evidence_assessment} />
              <ul className="mt-3 space-y-1.5 text-sm leading-relaxed text-muted">
                {comparison.evidence_assessment.rationale.map((r) => (
                  <li key={r} className="flex gap-2">
                    <span aria-hidden className="text-accent">
                      ·
                    </span>
                    <span>{r}</span>
                  </li>
                ))}
              </ul>
            </div>
          </Card>
          {result.evidence.length > 0 && (
            <ul className="mt-4 grid gap-3 md:grid-cols-2">
              {result.evidence.map((item) => (
                <li key={item.statement}>
                  <Card className="h-full">
                    <Badge tone={item.kind === "caveat" ? "warn" : "indian"}>
                      {item.kind.replace("_", " ")}
                    </Badge>
                    <p className="mt-2.5 text-sm leading-relaxed">{item.statement}</p>
                  </Card>
                </li>
              ))}
            </ul>
          )}
        </Section>

        {/* 8 — literature */}
        <Section
          index={5}
          title="Evidence and literature"
          lead="Published work relevant to this gene or variant, with its population context."
        >
          <LiteratureList literature={literature} />
        </Section>

        {/* 9 — provenance and limitations */}
        <Section
          index={6}
          title="Provenance and limitations"
          lead="Every source consulted, whether it answered, and what this result cannot tell you."
        >
          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <h3 className="text-base font-semibold">Sources consulted</h3>
              <ul className="mt-3 divide-y divide-border text-sm">
                {provenance.sources.map((s) => (
                  <li
                    key={s.provider_id}
                    className="flex flex-wrap items-start justify-between gap-2 py-2.5 first:pt-0 last:pb-0"
                  >
                    <span className="min-w-0">
                      <span className="font-medium">{s.label}</span>
                      <span className="block text-xs text-muted">
                        {s.kind.replace(/_/g, " ")}
                        {s.dataset_version && ` · ${s.dataset_version}`}
                      </span>
                    </span>
                    <Badge tone={s.configured ? "neutral" : "warn"}>
                      {s.configured ? "configured" : "not configured"}
                    </Badge>
                  </li>
                ))}
              </ul>
              <p className="mt-4 border-t border-border pt-3 text-xs tabular-nums text-muted">
                Generated {new Date(provenance.generated_at).toLocaleString()}
              </p>
            </Card>
            <div className="space-y-3">
              {limitations.map((l) => (
                <Callout key={l.code} title={l.code.replace(/_/g, " ")}>
                  {l.message}
                </Callout>
              ))}
            </div>
          </div>
        </Section>
      </div>
    </ReportPanel>
  );
}
