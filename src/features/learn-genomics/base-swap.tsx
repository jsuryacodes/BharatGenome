"use client";

import { useState } from "react";

const SEQ = ["A", "C", "G", "T", "G", "A", "C", "T"];

const MEANING: Record<number, string> = {
  0: "Change the first letter and the position still exists — but the two versions are now two alleles, and we can count how common each one is in a group.",
  1: "Most single-letter changes sit outside a gene and change nothing measurable. They are still useful: they mark a position where populations can differ.",
  2: "Inside a gene, one swapped letter can change the protein recipe — this is the kind of variant that ends up in the literature.",
  3: "Swap this letter and you have a SNP: one position, two versions, different frequencies in different populations.",
  4: "Nearby letters tend to be inherited together, so changing this one often travels with its neighbours — that is linkage disequilibrium.",
  5: "A variant here might be common in one population and near-absent in another. That difference is exactly what BharatGenome reports.",
  6: "Frequencies are counted per population, so the same swap gets a different number depending on whom you asked.",
  7: "Every letter has a coordinate on the reference genome — that is how two datasets know they mean the same spot.",
};

/** Tiny "test yourself" moment: tap a base, see what changing it means. */
export function BaseSwap() {
  const [picked, setPicked] = useState<number | null>(null);

  return (
    <div className="rounded-xl border border-border bg-surface p-5">
      <p className="text-sm font-semibold">Try it: pick a letter</p>
      <p className="mt-1 text-sm leading-relaxed text-muted">
        This is a short stretch of DNA. Choose any base to see what a change at
        that position would mean.
      </p>

      <div className="mt-4 flex flex-wrap gap-1.5">
        {SEQ.map((b, i) => (
          <button
            key={i}
            type="button"
            onClick={() => setPicked(picked === i ? null : i)}
            aria-pressed={picked === i}
            className={`flex h-9 w-9 items-center justify-center rounded-md border font-mono text-sm transition-colors ${
              picked === i
                ? "border-accent bg-accent-soft font-bold text-accent"
                : "border-border bg-bg text-muted hover:border-accent/40 hover:text-fg"
            }`}
          >
            {picked === i ? (b === "A" ? "G" : "A") : b}
          </button>
        ))}
      </div>

      <p
        aria-live="polite"
        className="mt-3 min-h-[3.5rem] text-sm leading-relaxed text-muted"
      >
        {picked === null
          ? "Nothing changed yet — every person's copy reads the same here."
          : MEANING[picked]}
      </p>
    </div>
  );
}
