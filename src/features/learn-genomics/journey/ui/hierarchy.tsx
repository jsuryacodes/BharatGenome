"use client";

import { CHAPTERS, RUNG_REVEALED_AT, type Rung } from "../chapters";

/**
 * The containment ladder: genome down to nucleotide, indented so the nesting is
 * the shape of the thing rather than a list of words. Rungs light up as the
 * journey introduces them, so by the genome chapter the whole hierarchy is on
 * screen at once.
 *
 * The 3D world is what actually teaches this — the camera physically travels
 * through every level. This is the reference card beside it.
 */
const LADDER: readonly { rung: Rung; label: string; depth: number; note?: string }[] = [
  { rung: "genome", label: "Genome", depth: 0 },
  { rung: "chromosome", label: "Chromosomes", depth: 1 },
  { rung: "dna", label: "DNA", depth: 2 },
  { rung: "gene", label: "Genes", depth: 3, note: "a region of DNA" },
  { rung: "sequence", label: "DNA sequence", depth: 3, note: "A T G C…" },
  { rung: "base", label: "Base pairs", depth: 4 },
  { rung: "nucleotide", label: "Nucleotides", depth: 5 },
];

/** Chapters the ladder is relevant to: from DNA up to the last sequence-level one. */
const SHOW_FROM = 1;
const SHOW_TO = 10;

export function HierarchyLadder({ active }: { active: number }) {
  const visible = active >= SHOW_FROM && active <= SHOW_TO;
  const current = CHAPTERS[active]?.rung;

  return (
    <aside
      aria-hidden
      className={`pointer-events-none fixed bottom-6 left-4 z-20 hidden transition-opacity duration-500 lg:block xl:left-8 ${
        visible ? "opacity-100" : "opacity-0"
      }`}
    >
      <p className="mb-1.5 text-[9px] font-semibold uppercase tracking-[0.16em] text-muted">
        One inside the next
      </p>
      <ol className="space-y-[1px]">
        {LADDER.map((step) => {
          const revealed = RUNG_REVEALED_AT[step.rung] <= active;
          const isCurrent = step.rung === current;
          return (
            <li
              key={step.rung}
              style={{ paddingLeft: `${step.depth * 0.6}rem` }}
              className="flex items-baseline gap-1.5 leading-tight"
            >
              {step.depth > 0 && (
                <span
                  className={`text-[10px] ${revealed ? "text-border" : "text-border/50"}`}
                >
                  └
                </span>
              )}
              <span
                className={`text-[11px] transition-colors duration-300 ${
                  isCurrent
                    ? "font-semibold text-accent"
                    : revealed
                      ? "text-fg"
                      : "text-muted/40"
                }`}
              >
                {step.label}
              </span>
              {step.note && revealed && (
                <span className="font-mono text-[9px] text-muted/70">
                  {step.note}
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </aside>
  );
}

/** The same ladder, laid out for the recap at the end of the page. */
export function HierarchyDiagram() {
  return (
    <ol className="space-y-1">
      {LADDER.map((step) => (
        <li
          key={step.rung}
          style={{ paddingLeft: `${step.depth * 1.1}rem` }}
          className="flex items-baseline gap-2"
        >
          {step.depth > 0 && (
            <span aria-hidden className="text-sm text-border">
              └
            </span>
          )}
          <span className="text-sm font-semibold">{step.label}</span>
          {step.note && (
            <span className="font-mono text-xs text-muted">{step.note}</span>
          )}
        </li>
      ))}
    </ol>
  );
}
