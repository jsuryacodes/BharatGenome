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

export function ConceptCard({ concept }: { concept: Concept }) {
  return (
    <Card className="flex h-full flex-col">
      <h3 id={concept.id} className="scroll-mt-20 text-base font-semibold">
        {concept.term}
      </h3>
      <p className="mt-2 text-sm leading-relaxed">{concept.simple}</p>

      {concept.analogy && (
        <p className="mt-3 rounded-lg bg-bg px-3 py-2 text-sm leading-relaxed text-muted">
          <span className="font-medium text-fg">Think of it like: </span>
          {concept.analogy}
        </p>
      )}

      {concept.visual && <div className="mt-4">{concept.visual}</div>}

      <p className="mt-auto pt-4 text-sm leading-relaxed text-muted">
        <span className="font-medium text-accent">Why this matters to BharatGenome: </span>
        {concept.whyItMatters}
      </p>
    </Card>
  );
}

/** Tiny reusable visuals — deliberately plain, clarity over spectacle. */

export function BaseStrip({ highlight }: { highlight?: number }) {
  const bases = ["A", "C", "G", "T", "T", "A", "G", "C"];
  return (
    <div className="flex gap-1 font-mono text-xs">
      {bases.map((b, i) => (
        <span
          key={i}
          className={`flex h-7 w-7 items-center justify-center rounded border ${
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
    <div className="space-y-2 text-xs">
      {[
        { label: leftLabel, value: left, color: "var(--accent)" },
        { label: rightLabel, value: right, color: "var(--global)" },
      ].map((row) => (
        <div key={row.label} className="flex items-center gap-2">
          <span className="w-20 shrink-0 text-muted">{row.label}</span>
          <span className="h-3 flex-1 overflow-hidden rounded-full bg-bg">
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
