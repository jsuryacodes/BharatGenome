import { Badge, Card } from "@/components/ui";
import { StatusBadge } from "@/features/explore/status";
import type { ComparisonResult, PopulationEvidence } from "@/lib/types";
import { AlleleFrequencyBar } from "./allele-frequency-bar";

function EvidenceColumn({
  evidence,
  scope,
  fallbackLabel,
  fallbackMessage,
}: {
  evidence: PopulationEvidence | undefined;
  scope: "indian" | "global";
  fallbackLabel: string;
  fallbackMessage: string;
}) {
  const rail = scope === "indian" ? "border-l-accent" : "border-l-global";

  if (!evidence) {
    return (
      <Card className={`h-full border-l-2 ${rail}`}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm font-medium">{fallbackLabel}</p>
          <Badge tone="warn">no provider</Badge>
        </div>
        <p className="mt-3 text-xs leading-relaxed text-muted">{fallbackMessage}</p>
      </Card>
    );
  }

  return (
    <Card className={`h-full border-l-2 ${rail}`}>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-2 border-b border-border pb-3">
        <div className="min-w-0">
          <p className="text-sm font-semibold">{evidence.population_label}</p>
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
        <p className="mt-3 border-t border-border pt-3 text-xs text-muted">
          Dataset version:{" "}
          <span className="font-mono">{evidence.dataset_version}</span>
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

const DIRECTION_TONE = {
  higher_in_indian: "indian",
  higher_in_global: "global",
  similar: "neutral",
  unknown: "warn",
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
          scope="indian"
          fallbackLabel="Indian population"
          fallbackMessage="No Indian population provider is registered."
        />
        <EvidenceColumn
          evidence={globalEvidence[0]}
          scope="global"
          fallbackLabel="Global reference population"
          fallbackMessage="No global reference provider is registered."
        />
      </div>

      {deltas.length > 0 && (
        <Card>
          <h3 className="text-base font-semibold">Allele frequency differences</h3>
          <p className="mt-1 text-sm leading-relaxed text-muted">
            How far each allele&apos;s Indian frequency sits from the global
            reference figure. A dash means one side supplied nothing, so no
            difference exists to report.
          </p>
          <div className="mt-4 -mx-5 overflow-x-auto px-5">
            <table className="w-full min-w-[560px] text-sm">
              <caption className="sr-only">
                Per-allele Indian and global frequencies with absolute
                difference, fold change, and direction.
              </caption>
              <thead className="text-left text-xs uppercase tracking-wide text-muted">
                <tr className="border-b border-border">
                  <th scope="col" className="pb-2 pr-4 font-medium">Allele</th>
                  <th scope="col" className="pb-2 pr-4 font-medium">
                    <span className="text-accent">Indian</span>
                  </th>
                  <th scope="col" className="pb-2 pr-4 font-medium">
                    <span className="text-global">Global</span>
                  </th>
                  <th scope="col" className="pb-2 pr-4 font-medium">Difference</th>
                  <th scope="col" className="pb-2 pr-4 font-medium">Fold change</th>
                  <th scope="col" className="pb-2 font-medium">Direction</th>
                </tr>
              </thead>
              <tbody className="tabular-nums">
                {deltas.map((d) => (
                  <tr key={d.allele} className="border-b border-border last:border-0">
                    <th
                      scope="row"
                      className="py-2.5 pr-4 text-left font-mono font-semibold"
                    >
                      {d.allele}
                    </th>
                    <td className="py-2.5 pr-4">{pct(d.indian_frequency)}</td>
                    <td className="py-2.5 pr-4">{pct(d.global_frequency)}</td>
                    <td className="py-2.5 pr-4">{pct(d.absolute_difference)}</td>
                    <td className="py-2.5 pr-4">
                      {d.fold_change === null ? "—" : `${d.fold_change.toFixed(2)}×`}
                    </td>
                    <td className="py-2.5">
                      <Badge tone={DIRECTION_TONE[d.direction]}>
                        {DIRECTION_LABEL[d.direction]}
                      </Badge>
                    </td>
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
          <ul className="mt-2.5 space-y-1.5 text-sm leading-relaxed text-muted">
            {comparison.coverage.notes.map((note) => (
              <li key={note} className="flex gap-2">
                <span aria-hidden className="text-accent">
                  ·
                </span>
                <span>{note}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
