import type { ReactNode } from "react";
import { Card } from "@/components/ui";

export interface Concept {
  id: string;
  term: string;
  simple: string;
  analogy?: string;
  visual?: ReactNode;
  whyItMatters: string;
}

function Chevron() {
  return (
    <svg
      aria-hidden
      viewBox="0 0 16 16"
      className="h-3.5 w-3.5 shrink-0 text-muted transition-transform duration-200 group-open:rotate-180"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M4 6l4 4 4-4" />
    </svg>
  );
}

function Disclosure({
  label,
  accent,
  children,
}: {
  label: string;
  accent?: boolean;
  children: ReactNode;
}) {
  return (
    <details className="group mt-2.5 rounded-lg border border-border bg-bg">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-3 py-2 text-[13px] font-medium transition-colors hover:text-accent [&::-webkit-details-marker]:hidden">
        <span className={accent ? "text-accent" : undefined}>{label}</span>
        <Chevron />
      </summary>
      <p className="px-3 pb-3 text-sm leading-relaxed text-muted">{children}</p>
    </details>
  );
}

export function ConceptCard({
  concept,
  step,
}: {
  concept: Concept;
  step?: number;
}) {
  return (
    <Card className="lift flex h-full flex-col">
      <div className="flex items-start gap-2">
        {step !== undefined && (
          <span
            aria-hidden
            className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-accent/30 bg-accent-soft text-[10px] font-semibold tabular-nums text-accent"
          >
            {step}
          </span>
        )}
        <h3 id={concept.id} className="scroll-mt-24 text-base font-semibold">
          {concept.term}
        </h3>
      </div>

      <p className="mt-2 text-sm leading-relaxed">{concept.simple}</p>

      {concept.visual && <div className="mt-4">{concept.visual}</div>}

      <div className="mt-auto pt-3">
        {concept.analogy && (
          <Disclosure label="Think of it like…">{concept.analogy}</Disclosure>
        )}
        <Disclosure label="Why this matters to BharatGenome" accent>
          {concept.whyItMatters}
        </Disclosure>
      </div>
    </Card>
  );
}

/* ---------------------------------------------------------------- visuals
   Colour rule across every figure: accent = Indian / the variant allele,
   global blue = reference / global. Purely decorative, so aria-hidden.     */

export function BaseStrip({ highlight }: { highlight?: number }) {
  const bases = ["A", "C", "G", "T", "T", "A", "G", "C"];
  return (
    <div aria-hidden className="flex gap-1 font-mono text-xs">
      {bases.map((b, i) => (
        <span
          key={i}
          className={`flex h-7 w-full max-w-7 items-center justify-center rounded border ${
            i === highlight
              ? "border-accent bg-accent-soft font-bold text-accent"
              : "border-border bg-bg text-muted"
          }`}
        >
          {b}
        </span>
      ))}
    </div>
  );
}

/** DNA as a paired ladder; one rung is the variant. */
export function BaseLadder({ variantRung = 3 }: { variantRung?: number }) {
  const pairs = [
    ["A", "T"],
    ["C", "G"],
    ["T", "A"],
    ["G", "C"],
    ["A", "T"],
    ["C", "G"],
  ];
  return (
    <div aria-hidden className="space-y-1">
      {pairs.map(([l, r], i) => {
        const on = i === variantRung;
        return (
          <div key={i} className="flex items-center gap-1.5 font-mono text-[11px]">
            <span
              className={`flex h-5 w-6 items-center justify-center rounded-sm border ${
                on
                  ? "border-accent bg-accent-soft font-bold text-accent"
                  : "border-border bg-bg text-muted"
              }`}
            >
              {l}
            </span>
            <span
              className={`h-px flex-1 ${on ? "bg-accent" : "bg-border"}`}
            />
            <span
              className={`flex h-5 w-6 items-center justify-center rounded-sm border ${
                on
                  ? "border-accent bg-accent-soft font-bold text-accent"
                  : "border-border bg-bg text-muted"
              }`}
            >
              {r}
            </span>
            {on && (
              <span className="ml-1 shrink-0 text-[10px] font-sans text-accent">
                variant
              </span>
            )}
          </div>
        );
      })}
    </div>
  );
}

/** Same position, different letters across four people. */
export function PeopleStrip() {
  const rows = [
    ["A", "C", "G", "T", "C"],
    ["A", "C", "A", "T", "C"],
    ["A", "C", "G", "T", "C"],
    ["A", "C", "A", "T", "C"],
  ];
  return (
    <div aria-hidden className="space-y-1">
      {rows.map((row, r) => (
        <div key={r} className="flex items-center gap-1 font-mono text-[11px]">
          <span className="w-14 shrink-0 font-sans text-[10px] text-muted">
            person {r + 1}
          </span>
          {row.map((b, i) => (
            <span
              key={i}
              className={`flex h-5 w-5 items-center justify-center rounded-sm border ${
                i === 2
                  ? "border-accent bg-accent-soft font-bold text-accent"
                  : "border-border bg-bg text-muted"
              }`}
            >
              {b}
            </span>
          ))}
        </div>
      ))}
      <p className="pt-1 text-[11px] text-muted">
        Same position, different letters — that column is the variant.
      </p>
    </div>
  );
}

/** 100 people; the highlighted share carries the allele. */
export function DotGrid({
  percent,
  caption,
}: {
  percent: number;
  caption?: string;
}) {
  const filled = Math.round(percent);
  return (
    <div aria-hidden className="space-y-2">
      <div className="grid grid-cols-10 gap-1">
        {Array.from({ length: 100 }, (_, i) => (
          <span
            key={i}
            className={`aspect-square rounded-full ${
              i < filled ? "bg-accent" : "bg-border"
            }`}
          />
        ))}
      </div>
      <p className="text-[11px] text-muted">
        {caption ?? `${filled} in 100 copies carry this allele.`}
      </p>
    </div>
  );
}

/** One shared template vs the many real genomes it is used to describe. */
export function ReferenceTemplate() {
  return (
    <div aria-hidden className="space-y-2">
      <div className="flex items-center gap-2">
        <span className="w-16 shrink-0 text-[10px] text-muted">reference</span>
        <span className="h-3 flex-1 rounded-full border border-global/40 bg-global-soft" />
      </div>
      <div className="space-y-1">
        {[0.92, 0.88, 0.95, 0.9].map((w, i) => (
          <div key={i} className="flex items-center gap-2">
            <span className="w-16 shrink-0 text-[10px] text-muted">
              {i === 0 ? "genomes" : ""}
            </span>
            <span className="h-2 flex-1 overflow-hidden rounded-full bg-bg">
              <span
                className="block h-full rounded-full bg-accent/50"
                style={{ width: `${w * 100}%` }}
              />
            </span>
          </div>
        ))}
      </div>
      <p className="text-[11px] text-muted">
        One agreed map; every real genome differs from it somewhere.
      </p>
    </div>
  );
}

export function TwoBars({
  left,
  right,
  leftLabel,
  rightLabel,
}: {
  left: number;
  right: number;
  leftLabel: string;
  rightLabel: string;
}) {
  return (
    <div aria-hidden className="space-y-2 text-xs">
      {[
        { label: leftLabel, value: left, color: "var(--accent)" },
        { label: rightLabel, value: right, color: "var(--global)" },
      ].map((row) => (
        <div key={row.label} className="flex items-center gap-2">
          <span className="w-20 shrink-0 text-muted">{row.label}</span>
          <span className="h-3 min-w-0 flex-1 overflow-hidden rounded-full bg-bg">
            <span
              className="block h-full rounded-full"
              style={{ width: `${row.value * 100}%`, background: row.color }}
            />
          </span>
          <span className="w-10 shrink-0 text-right tabular-nums text-muted">
            {Math.round(row.value * 100)}%
          </span>
        </div>
      ))}
    </div>
  );
}

export function Chips({ items }: { items: string[] }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((item) => (
        <span
          key={item}
          className="rounded-md border border-border bg-bg px-2 py-1 text-xs text-muted"
        >
          {item}
        </span>
      ))}
    </div>
  );
}
