"use client";

import { useId, useState } from "react";
import type { AnalyzeProgress } from "@/lib/api";
import type { QueryKind } from "@/lib/types";

/**
 * Real, public identifiers used ONLY as example input formats.
 * They are never presented as results and carry no frequency data.
 */
const EXAMPLES: { value: string; kind: string }[] = [
  { value: "MTHFR", kind: "gene symbol" },
  { value: "BRCA1", kind: "gene symbol" },
  { value: "rs1801133", kind: "rsID" },
  { value: "chr1-11796321-G-A", kind: "variant" },
];

const KINDS: { value: QueryKind; label: string; short: string }[] = [
  { value: "auto", label: "Detect automatically", short: "Auto" },
  { value: "gene", label: "Gene symbol", short: "Gene" },
  { value: "variant", label: "Variant", short: "Variant" },
  { value: "rsid", label: "rsID", short: "rsID" },
];

/** What the input *looks* like — a formatting hint, never a lookup. */
function detectShape(raw: string): Exclude<QueryKind, "auto"> | null {
  const q = raw.trim();
  if (!q) return null;
  if (/^rs\d+$/i.test(q)) return "rsid";
  if (/^(chr)?[\dXYMT]+[-:_]\d+[-:_][ACGT]+[-:_][ACGT]+$/i.test(q)) return "variant";
  if (/^[A-Z][A-Z0-9-]{1,14}$/i.test(q)) return "gene";
  return null;
}

const SHAPE_LABEL: Record<Exclude<QueryKind, "auto">, string> = {
  gene: "gene symbol",
  variant: "variant notation",
  rsid: "rsID",
};

/**
 * How far the backend has actually got.
 *
 * Every step shown here is one the pipeline reported as finished, so the bar
 * only moves when work completed. Until the first step lands the total is not
 * yet knowable — the query kind decides which sources are queried — so the
 * track pulses at zero rather than inventing a head start.
 */
function ComparisonProgress({ progress }: { progress: AnalyzeProgress | null }) {
  const percent = progress
    ? Math.round((progress.done / progress.total) * 100)
    : 0;
  return (
    <div className="mt-4 border-t border-border pt-4">
      <div className="mb-2 flex items-baseline justify-between gap-3">
        <p className="min-w-0 truncate text-xs font-medium">
          {progress?.label ?? "Resolving the query…"}
        </p>
        <p className="shrink-0 font-mono text-xs tabular-nums text-muted">
          {progress ? `${progress.done}/${progress.total} steps` : "—"}
        </p>
      </div>
      <div
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={progress?.total}
        aria-valuenow={progress?.done}
        aria-valuetext={progress?.label ?? "Resolving the query"}
        className={`h-1.5 w-full overflow-hidden rounded-full border border-border bg-bg ${
          progress ? "" : "anim-pulse-soft"
        }`}
      >
        <div
          className="h-full rounded-full bg-accent transition-[width] duration-500 ease-out"
          style={{ width: `${percent}%` }}
        />
      </div>
      <p className="mt-2 text-xs leading-relaxed text-muted">
        Each step is reported when the backend finishes it. Nothing here is
        timed or estimated, so the bar can pause while a slow source answers.
      </p>
    </div>
  );
}

export function SearchBar({
  onSearch,
  pending,
  progress,
}: {
  onSearch: (query: string, kind: QueryKind) => void;
  pending: boolean;
  progress: AnalyzeProgress | null;
}) {
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState<QueryKind>("auto");
  const uid = useId();
  const inputId = `${uid}-query`;
  const hintId = `${uid}-hint`;

  const trimmed = query.trim();
  const shape = detectShape(trimmed);
  const hint = !trimmed
    ? "Accepts a gene symbol (MTHFR), a variant (chr1-11796321-G-A), or an rsID (rs1801133)."
    : shape
      ? `Looks like a ${SHAPE_LABEL[shape]}.${kind === "auto" ? "" : ` Sending as ${SHAPE_LABEL[kind]}.`}`
      : "Unrecognised format — it will still be sent, and the resolver will report if it cannot be read.";

  return (
    <div className="rounded-2xl border border-border bg-surface p-4 sm:p-6">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (trimmed && !pending) onSearch(trimmed, kind);
        }}
        className="space-y-3"
      >
        <label
          htmlFor={inputId}
          className="block text-xs font-semibold uppercase tracking-[0.14em] text-accent"
        >
          Genomic query
        </label>

        <div className="flex flex-col gap-3 lg:flex-row lg:items-stretch">
          <div className="relative min-w-0 flex-1">
            <input
              id={inputId}
              name="query"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              aria-describedby={hintId}
              aria-busy={pending}
              disabled={pending}
              autoComplete="off"
              autoCorrect="off"
              autoCapitalize="off"
              spellCheck={false}
              enterKeyHint="search"
              placeholder="MTHFR, rs1801133, chr1-11796321-G-A"
              className="w-full rounded-xl border border-border bg-bg px-4 py-3.5 pr-11 font-mono text-base tracking-tight outline-none transition-colors placeholder:font-sans placeholder:text-muted focus:border-accent disabled:opacity-60 sm:text-[17px]"
            />
            {pending && (
              <span
                aria-hidden
                className="anim-pulse-soft absolute right-4 top-1/2 h-2.5 w-2.5 -translate-y-1/2 rounded-full bg-accent"
              />
            )}
          </div>

          <div className="flex min-w-0 gap-3">
            <label className="sr-only" htmlFor={`${uid}-kind`}>
              Query type
            </label>
            <select
              id={`${uid}-kind`}
              value={kind}
              disabled={pending}
              onChange={(e) => setKind(e.target.value as QueryKind)}
              className="min-w-0 flex-1 rounded-xl border border-border bg-bg px-3 py-3.5 text-base outline-none focus:border-accent disabled:opacity-60 sm:text-sm lg:w-44 lg:flex-none"
            >
              {KINDS.map((k) => (
                <option key={k.value} value={k.value}>
                  {k.label}
                </option>
              ))}
            </select>
            <button
              type="submit"
              disabled={pending || !trimmed}
              className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-accent px-5 py-3.5 text-base font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-45 sm:text-sm lg:px-7"
            >
              {pending && (
                <span
                  aria-hidden
                  className="anim-pulse-soft h-2 w-2 rounded-full bg-white"
                />
              )}
              {pending ? "Comparing…" : "Compare"}
            </button>
          </div>
        </div>

        <p id={hintId} aria-live="polite" className="text-xs leading-relaxed text-muted">
          {pending ? "Querying each configured provider…" : hint}
        </p>
      </form>

      {pending && <ComparisonProgress progress={progress} />}

      <div className="mt-4 border-t border-border pt-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-muted">Example inputs</span>
          {EXAMPLES.map((e) => (
            <button
              key={e.value}
              type="button"
              disabled={pending}
              onClick={() => {
                setQuery(e.value);
                setKind("auto");
              }}
              className="rounded-full border border-border bg-bg px-3 py-1 font-mono text-xs transition-colors hover:border-accent/50 hover:text-accent disabled:opacity-50"
            >
              {e.value}
              <span className="sr-only"> — example {e.kind}</span>
            </button>
          ))}
        </div>
        <p className="mt-2 text-xs leading-relaxed text-muted">
          Public identifiers shown as accepted input formats only. They are not
          results, not cached data, and carry no frequencies of their own.
        </p>
      </div>
    </div>
  );
}
