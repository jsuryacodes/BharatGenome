import { Card } from "@/components/ui";
import { StatusBadge } from "@/features/explore/status";
import type { ComparisonResult, PopulationEvidence } from "@/lib/types";
import { AlleleFrequencyBar } from "./allele-frequency-bar";

function EvidenceColumn({
  evidence,
  fallbackLabel,
  fallbackMessage,
}: {
  evidence: PopulationEvidence | undefined;
  fallbackLabel: string;
  fallbackMessage: string;
}) {
  if (!evidence) {
    return (
      <Card>
        <p className="text-sm font-medium">{fallbackLabel}</p>
        <p className="mt-2 text-xs text-muted">{fallbackMessage}</p>
      </Card>
    );
  }
  return (
    <Card>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-sm font-medium">{evidence.population_label}</p>
          <p className="text-xs text-muted">{evidence.provider_label}</p>
        </div>
        <StatusBadge status={evidence.status} />
      </div>
      <AlleleFrequencyBar
        label="Allele frequencies"
        sublabel={
          evidence.sample_size
            ? `n = ${evidence.sample_size.toLocaleString()}`
            : "sample size not reported"
        }
        frequencies={evidence.frequencies}
        emptyMessage={evidence.message ?? "No allele frequencies available."}
      />
      {evidence.dataset_version && (
        <p className="mt-3 text-xs text-muted">
          Dataset version: {evidence.dataset_version}
        </p>
      )}
    </Card>
  );
}

function pct(value: number | null) {
  return value === null ? "—" : `${(value * 100).toFixed(1)}%`;
}

const DIRECTION_LABEL = {
  higher_in_indian: "Higher in Indian",
  higher_in_global: "Higher in global",
  similar: "Similar",
  unknown: "Not comparable",
} as const;

export function ComparisonPanel({
  indian,
  global: globalEvidence,
  comparison,
}: {
  indian: PopulationEvidence[];
  global: PopulationEvidence[];
  comparison: ComparisonResult;
}) {
  const deltas = comparison.allele_frequency_deltas;
  return (
    <div className="space-y-5">
      <div className="grid gap-4 md:grid-cols-2">
        <EvidenceColumn
          evidence={indian[0]}
          fallbackLabel="Indian population"
          fallbackMessage="No Indian population provider is registered."
        />
        <EvidenceColumn
          evidence={globalEvidence[0]}
          fallbackLabel="Global reference population"
          fallbackMessage="No global reference provider is registered."
        />
      </div>

      {deltas.length > 0 && (
        <Card>
          <h3 className="text-base font-semibold">Allele frequency differences</h3>
          <p className="mt-1 text-sm text-muted">
            How far each allele&apos;s Indian frequency sits from the global
            reference figure.
          </p>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[520px] text-sm">
              <thead className="text-left text-xs uppercase tracking-wide text-muted">
                <tr className="border-b border-border">
                  <th className="pb-2 pr-4 font-medium">Allele</th>
                  <th className="pb-2 pr-4 font-medium">Indian</th>
                  <th className="pb-2 pr-4 font-medium">Global</th>
                  <th className="pb-2 pr-4 font-medium">Difference</th>
                  <th className="pb-2 pr-4 font-medium">Fold change</th>
                  <th className="pb-2 font-medium">Direction</th>
                </tr>
              </thead>
              <tbody className="tabular-nums">
                {deltas.map((d) => (
                  <tr key={d.allele} className="border-b border-border last:border-0">
                    <td className="py-2 pr-4 font-mono font-semibold">{d.allele}</td>
                    <td className="py-2 pr-4">{pct(d.indian_frequency)}</td>
                    <td className="py-2 pr-4">{pct(d.global_frequency)}</td>
                    <td className="py-2 pr-4">{pct(d.absolute_difference)}</td>
                    <td className="py-2 pr-4">
                      {d.fold_change === null ? "—" : `${d.fold_change.toFixed(2)}×`}
                    </td>
                    <td className="py-2 text-xs">{DIRECTION_LABEL[d.direction]}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {comparison.coverage.notes.length > 0 && (
        <Card>
          <h3 className="text-base font-semibold">Data availability</h3>
          <ul className="mt-2 space-y-1.5 text-sm text-muted">
            {comparison.coverage.notes.map((note) => (
              <li key={note}>• {note}</li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
