"use client";

import { useState } from "react";
import type { QueryKind } from "@/lib/types";

const EXAMPLES: { label: string; value: string; kind: string }[] = [
  { label: "MTHFR", value: "MTHFR", kind: "gene symbol" },
  { label: "rs1801133", value: "rs1801133", kind: "rsID" },
  { label: "chr1-11796321-G-A", value: "chr1-11796321-G-A", kind: "variant" },
];

const KINDS: { value: QueryKind; label: string }[] = [
  { value: "auto", label: "Detect automatically" },
  { value: "gene", label: "Gene symbol" },
  { value: "variant", label: "Variant" },
  { value: "rsid", label: "rsID" },
];

export function SearchBar({
  onSearch,
  pending,
}: {
  onSearch: (query: string, kind: QueryKind) => void;
  pending: boolean;
}) {
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState<QueryKind>("auto");

  return (
    <div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (query.trim()) onSearch(query.trim(), kind);
        }}
        className="flex flex-col gap-3 sm:flex-row"
      >
        <label className="sr-only" htmlFor="genomic-query">
          Gene symbol, variant, or rsID
        </label>
        <input
          id="genomic-query"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search a gene symbol, variant, or rsID"
          className="flex-1 rounded-lg border border-border bg-surface px-4 py-3 text-[15px] outline-none placeholder:text-muted focus:border-accent"
        />
        <label className="sr-only" htmlFor="genomic-kind">
          Query type
        </label>
        <select
          id="genomic-kind"
          value={kind}
          onChange={(e) => setKind(e.target.value as QueryKind)}
          className="rounded-lg border border-border bg-surface px-3 py-3 text-sm"
        >
          {KINDS.map((k) => (
            <option key={k.value} value={k.value}>
              {k.label}
            </option>
          ))}
        </select>
        <button
          type="submit"
          disabled={pending || !query.trim()}
          className="rounded-lg bg-accent px-6 py-3 text-sm font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-50"
        >
          {pending ? "Comparing…" : "Compare"}
        </button>
      </form>

      <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-muted">
        <span>Try:</span>
        {EXAMPLES.map((e) => (
          <button
            key={e.value}
            type="button"
            onClick={() => {
              setQuery(e.value);
              setKind("auto");
            }}
            className="rounded-full border border-border bg-surface px-2.5 py-1 font-mono transition-colors hover:border-accent/40"
            title={`Example ${e.kind}`}
          >
            {e.label}
          </button>
        ))}
        <span>
          — examples of accepted input formats, not saved or suggested results.
        </span>
      </div>
    </div>
  );
}
