import type { ReactNode } from "react";
import { Badge, Callout, Card, Stat } from "@/components/ui";
import { LiteratureList } from "@/features/literature/literature-list";
import { ComparisonPanel } from "@/features/population-comparison/comparison-panel";
import type { AnalyzeResponse } from "@/lib/types";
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
    <section className="scroll-mt-20">
      <div className="mb-3 flex items-baseline gap-3">
        <span className="text-xs font-semibold tabular-nums text-accent">
          {String(index).padStart(2, "0")}
        </span>
        <div>
          <h2 className="text-lg font-semibold tracking-tight">{title}</h2>
          {lead && <p className="mt-1 text-sm text-muted">{lead}</p>}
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

export function ResultView({ result }: { result: AnalyzeResponse }) {
  const { identity, comparison, literature, provenance, limitations } = result;

  return (
    <div className="space-y-12">
      {/* 1 — identity */}
      <Section
        index={1}
        title="Variant / gene identity"
        lead="What BharatGenome understood your query to refer to."
      >
        <Card>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="font-mono text-lg font-semibold">
                {identity.resolved_query}
              </span>
              <Badge>{identity.kind}</Badge>
            </div>
            <StatusBadge status={identity.status} />
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Gene" value={identity.gene_symbol ?? "—"} />
            <Stat label="rsID" value={identity.rsid ?? "—"} />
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
          {identity.message && (
            <p className="mt-4 text-sm text-muted">{identity.message}</p>
          )}
        </Card>
      </Section>

      {/* 2 — population context */}
      <Section
        index={2}
        title="Population context"
        lead="Which groups of people the numbers below describe, and which do not appear at all."
      >
        <Card>
          <div className="grid gap-3 sm:grid-cols-3">
            <Stat
              label="Indian evidence"
              value={comparison.coverage.indian_data_available ? "Available" : "Missing"}
            />
            <Stat
              label="Global evidence"
              value={comparison.coverage.global_data_available ? "Available" : "Missing"}
            />
            <Stat
              label="Comparable"
              value={comparison.coverage.comparable ? "Yes" : "No"}
              hint="both sides present"
            />
          </div>
          <p className="mt-4 text-sm leading-relaxed text-muted">
            A frequency only describes the population it was measured in. Indian
            population structure is deep and regional, so a single aggregate
            Indian figure is itself a simplification — it is a much closer
            starting point than a global average, not a substitute for
            cohort-level work.
          </p>
        </Card>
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
          <div className="mt-4 flex flex-wrap items-center gap-2">
            <span className="text-xs uppercase tracking-wide text-muted">
              Confidence
            </span>
            <Badge
              tone={
                comparison.evidence_assessment.confidence === "unknown"
                  ? "warn"
                  : "neutral"
              }
            >
              {CONFIDENCE_LABEL[comparison.evidence_assessment.confidence]}
            </Badge>
          </div>
          <ul className="mt-3 space-y-1.5 text-sm text-muted">
            {comparison.evidence_assessment.rationale.map((r) => (
              <li key={r}>• {r}</li>
            ))}
          </ul>
        </Card>
        {result.evidence.length > 0 && (
          <ul className="mt-4 grid gap-3 md:grid-cols-2">
            {result.evidence.map((item) => (
              <li key={item.statement}>
                <Card className="h-full">
                  <Badge tone={item.kind === "caveat" ? "warn" : "indian"}>
                    {item.kind.replace("_", " ")}
                  </Badge>
                  <p className="mt-2 text-sm leading-relaxed">{item.statement}</p>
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
            <ul className="mt-3 space-y-2.5 text-sm">
              {provenance.sources.map((s) => (
                <li key={s.provider_id} className="flex items-start justify-between gap-3">
                  <span>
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
            <p className="mt-4 text-xs text-muted">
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
  );
}
