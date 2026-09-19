import { Card } from "@/components/ui";
import type { AlleleProfile, PopulationFrequency } from "@/lib/types";

const GROUP_LABEL: Record<PopulationFrequency["group"], string> = {
  india: "Sampled in India",
  diaspora: "South Asian diaspora",
  global: "Global aggregates",
  continental: "Continental groups",
};

const GROUP_ORDER: PopulationFrequency["group"][] = [
  "india",
  "diaspora",
  "global",
  "continental",
];

/** Axis ceilings: the smallest that holds the largest value. */
const CEILINGS = [0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.25, 0.5, 0.75, 1];

function pct(value: number) {
  const p = value * 100;
  if (p === 0) return "0%";
  if (p < 0.1) return `${p.toFixed(3)}%`;
  if (p < 1) return `${p.toFixed(2)}%`;
  return `${p.toFixed(1)}%`;
}

function tick(value: number) {
  const p = value * 100;
  return `${Number.isInteger(p) ? p : p.toFixed(p < 1 ? 2 : 1)}%`;
}

function counts(row: PopulationFrequency) {
  return row.allele_count !== null && row.allele_number
    ? `${row.allele_count.toLocaleString()} of ${row.allele_number.toLocaleString()} alleles`
    : null;
}

function Row({ row, ceiling }: { row: PopulationFrequency; ceiling: number }) {
  const india = row.group === "india";
  const width = row.frequency === null ? 0 : (row.frequency / ceiling) * 100;
  const detail = counts(row);
  return (
    <li className="group relative grid grid-cols-[minmax(0,1fr)_4.5rem] items-center gap-x-3 gap-y-1 rounded-md px-1 py-1.5 hover:bg-bg sm:grid-cols-[minmax(0,13rem)_minmax(0,1fr)_4.5rem]">
      <span className="col-start-1 row-start-1 min-w-0 truncate text-sm" title={row.population}>
        {row.population}
        <span className="sr-only">
          {`, ${row.source}${detail ? `, ${detail}` : ""}${row.note ? `, ${row.note}` : ""}:`}
        </span>
      </span>

      {/* Track: on narrow screens it drops to its own line under the label. */}
      <span className="relative col-span-2 col-start-1 row-start-2 h-3.5 sm:col-span-1 sm:col-start-2 sm:row-start-1">
        {[0.25, 0.5, 0.75].map((t) => (
          <span
            key={t}
            aria-hidden
            className="absolute inset-y-0 w-px bg-[var(--grid)]"
            style={{ left: `${t * 100}%` }}
          />
        ))}
        {row.frequency === null ? (
          <span aria-hidden className="absolute inset-y-0 left-0 flex items-center whitespace-nowrap text-[11px] text-muted">
            no figure: source did not answer
          </span>
        ) : (
          <span
            aria-hidden
            className="absolute inset-y-0 left-0 rounded-r"
            style={{
              width: `${width}%`,
              minWidth: row.frequency > 0 ? 2 : 0,
              background: india ? "var(--chart-india)" : "var(--chart-global)",
            }}
          />
        )}
      </span>

      <span className="col-start-2 row-start-1 text-right font-mono text-xs tabular-nums sm:col-start-3 sm:text-sm">
        {row.frequency === null ? "n/a" : pct(row.frequency)}
      </span>

      {/* Per-mark hover tooltip; screen readers get the same facts inline. */}
      <span
        aria-hidden
        className="pointer-events-none absolute left-1 top-full z-10 mt-1 hidden w-72 max-w-[calc(100vw-3rem)] rounded-lg border border-border bg-surface p-3 text-xs leading-relaxed shadow-lg group-hover:block"
      >
        <span className="block font-medium text-fg">{row.population}</span>
        <span className="block text-muted">{row.source}</span>
        <span className="mt-1.5 block tabular-nums text-fg">
          {row.frequency === null ? "No frequency reported" : pct(row.frequency)}
          {detail && <span className="text-muted"> · {detail}</span>}
        </span>
        {row.note && <span className="mt-1 block text-muted">{row.note}</span>}
      </span>
    </li>
  );
}

/**
 * One allele across every population that reported it, on a single shared
 * axis, so the India-sampled figure can be read against the diaspora, global
 * and continental ones at a glance. A source that did not answer keeps its row
 * with no bar -- it is never drawn as zero.
 */
export function AlleleProfileChart({ profile }: { profile: AlleleProfile }) {
  const known = profile.rows
    .map((r) => r.frequency)
    .filter((f): f is number => f !== null);
  const max = Math.max(0, ...known);
  const ceiling = CEILINGS.find((c) => c >= max) ?? 1;

  return (
    <Card>
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h3 className="text-base font-semibold">
          How common the <span className="font-mono">{profile.allele}</span>{" "}
          allele is, population by population
        </h3>
        <span className="font-mono text-xs text-muted">{profile.variant}</span>
      </div>
      <p className="mt-1 text-sm leading-relaxed text-muted">{profile.basis}</p>

      <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted" aria-label="Legend">
        <li className="flex items-center gap-1.5">
          <span aria-hidden className="h-2.5 w-2.5 rounded-sm" style={{ background: "var(--chart-india)" }} />
          Sampled in India
        </li>
        <li className="flex items-center gap-1.5">
          <span aria-hidden className="h-2.5 w-2.5 rounded-sm" style={{ background: "var(--chart-global)" }} />
          Sampled outside India
        </li>
      </ul>

      <div aria-hidden className="mt-4 hidden grid-cols-[minmax(0,13rem)_minmax(0,1fr)_4.5rem] gap-x-3 px-1 text-[11px] tabular-nums text-muted sm:grid">
        <span />
        <span className="relative h-4">
          {[0, 0.5, 1].map((t) => (
            <span
              key={t}
              className="absolute top-0"
              style={{
                left: `${t * 100}%`,
                transform: t === 0 ? "none" : t === 1 ? "translateX(-100%)" : "translateX(-50%)",
              }}
            >
              {tick(ceiling * t)}
            </span>
          ))}
        </span>
        <span />
      </div>

      <div className="mt-1 space-y-3">
        {GROUP_ORDER.map((group) => {
          const rows = profile.rows.filter((r) => r.group === group);
          if (rows.length === 0) return null;
          return (
            <div key={group}>
              <p className="px-1 text-[11px] font-medium uppercase tracking-wide text-muted">
                {GROUP_LABEL[group]}
              </p>
              <ul className="mt-0.5">
                {rows.map((row) => (
                  <Row key={`${row.source}-${row.population}`} row={row} ceiling={ceiling} />
                ))}
              </ul>
            </div>
          );
        })}
      </div>

      <p className="mt-4 border-t border-border pt-3 text-xs leading-relaxed text-muted">
        Axis runs 0 to {tick(ceiling)}. Hover a row for its source and allele
        counts.
      </p>
    </Card>
  );
}
