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
 *
 * Colour is never the only channel: every segment is also named in the
 * legend below the bar, and the bar itself carries a text alternative.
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
  // Widths are true frequencies. Only when a provider's figures overshoot 1
  // (rounding) are they rescaled; when they fall short — e.g. a source that
  // reports the alternate allele alone — the remainder is left as empty track
  // rather than stretching one allele to fill the bar.
  const scale = total > 1 ? total : 1;
  const unknown = frequencies.filter((f) => f.frequency === null);

  return (
    <div>
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <p className="text-sm font-medium">{label}</p>
        {sublabel && <p className="text-xs tabular-nums text-muted">{sublabel}</p>}
      </div>

      {known.length === 0 ? (
        <div className="rounded-lg border border-dashed border-border bg-bg px-3 py-5 text-xs leading-relaxed text-muted">
          {emptyMessage ?? "No allele frequencies available."}
        </div>
      ) : (
        <>
          <div
            role="img"
            aria-label={`${label}: ${known
              .map((f) => `${f.allele} ${pct(f.frequency)}`)
              .join(", ")}`}
            className="flex h-9 w-full overflow-hidden rounded-lg border border-border"
          >
            {known.map((f, i) => (
              <div
                key={f.allele}
                className="flex items-center justify-center overflow-hidden font-mono text-[11px] font-semibold tabular-nums text-white"
                style={{
                  width: `${(f.frequency / scale) * 100}%`,
                  background: SWATCHES[i % SWATCHES.length],
                }}
                title={`${f.allele}: ${pct(f.frequency)}`}
              >
                {f.frequency / scale > 0.14 ? f.allele : ""}
              </div>
            ))}
          </div>
          <ul className="mt-2.5 flex flex-wrap gap-x-4 gap-y-1.5 text-xs">
            {known.map((f, i) => (
              <li key={f.allele} className="flex items-center gap-1.5">
                <span
                  aria-hidden
                  className="h-2.5 w-2.5 shrink-0 rounded-sm"
                  style={{ background: SWATCHES[i % SWATCHES.length] }}
                />
                <span className="font-mono font-medium">{f.allele}</span>
                <span className="tabular-nums text-muted">{pct(f.frequency)}</span>
              </li>
            ))}
          </ul>
        </>
      )}

      {unknown.length > 0 && (
        <p className="mt-2 text-xs leading-relaxed text-muted">
          Reported without a frequency:{" "}
          <span className="font-mono">{unknown.map((f) => f.allele).join(", ")}</span>
          . These alleles are listed but given no width — no value is inferred
          for them.
        </p>
      )}
    </div>
  );
}
