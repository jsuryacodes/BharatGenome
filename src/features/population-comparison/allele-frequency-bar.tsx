import type { AlleleFrequency } from "@/lib/types";

const SWATCHES = [
  "var(--accent)",
  "var(--global)",
  "var(--warn)",
  "var(--muted)",
];

function pct(value: number) {
  return `${(value * 100).toFixed(value * 100 < 10 ? 1 : 0)}%`;
}

/**
 * A single population's allele frequencies as one 100%-wide stacked bar.
 *
 * Renders only what a provider actually returned. Alleles with a null
 * frequency are listed but never given a width — we do not infer values.
 */
export function AlleleFrequencyBar({
  label,
  sublabel,
  frequencies,
  emptyMessage,
}: {
  label: string;
  sublabel?: string;
  frequencies: AlleleFrequency[];
  emptyMessage?: string;
}) {
  const known = frequencies.filter(
    (f): f is AlleleFrequency & { frequency: number } => f.frequency !== null,
  );
  const total = known.reduce((sum, f) => sum + f.frequency, 0);

  return (
    <div>
      <div className="mb-2 flex items-baseline justify-between gap-3">
        <p className="text-sm font-medium">{label}</p>
        {sublabel && <p className="text-xs text-muted">{sublabel}</p>}
      </div>

      {known.length === 0 ? (
        <div className="rounded-md border border-dashed border-border px-3 py-4 text-xs text-muted">
          {emptyMessage ?? "No allele frequencies available."}
        </div>
      ) : (
        <>
          <div className="flex h-8 w-full overflow-hidden rounded-md border border-border">
            {known.map((f, i) => (
              <div
                key={f.allele}
                className="flex items-center justify-center text-[11px] font-semibold text-white"
                style={{
                  width: `${(f.frequency / (total || 1)) * 100}%`,
                  background: SWATCHES[i % SWATCHES.length],
                }}
                title={`${f.allele}: ${pct(f.frequency)}`}
              >
                {f.frequency / (total || 1) > 0.12 ? f.allele : ""}
              </div>
            ))}
          </div>
          <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
            {known.map((f, i) => (
              <li key={f.allele} className="flex items-center gap-1.5">
                <span
                  aria-hidden
                  className="h-2.5 w-2.5 rounded-sm"
                  style={{ background: SWATCHES[i % SWATCHES.length] }}
                />
                <span className="font-mono">{f.allele}</span>
                <span className="tabular-nums">{pct(f.frequency)}</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
