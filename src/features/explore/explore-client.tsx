"use client";

import { useState } from "react";
import Link from "next/link";
import { Callout, Card } from "@/components/ui";
import { SearchBar } from "@/features/genomic-search/search-bar";
import { IllustrativeComparison } from "@/features/population-comparison/illustrative-comparison";
import { ApiError, api } from "@/lib/api";
import type { AnalyzeResponse, QueryKind } from "@/lib/types";
import { ResultView } from "./result-view";

export function ExploreClient() {
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function search(query: string, kind: QueryKind) {
    setPending(true);
    setError(null);
    try {
      setResult(await api.analyze({ query, kind }));
    } catch (e) {
      setResult(null);
      setError(
        e instanceof ApiError
          ? e.message
          : "Something went wrong running the comparison.",
      );
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="space-y-10">
      <SearchBar onSearch={search} pending={pending} />

      {error && <Callout title="Comparison could not run">{error}</Callout>}

      {!result && !error && (
        <div className="space-y-8">
          <Card>
            <h2 className="text-base font-semibold">What you can investigate here</h2>
            <ul className="mt-3 grid gap-3 text-sm leading-relaxed text-muted sm:grid-cols-3">
              <li>
                <span className="font-medium text-fg">A gene</span> — e.g. a
                symbol like MTHFR, to see how its variants are represented.
              </li>
              <li>
                <span className="font-medium text-fg">A variant</span> — a
                specific position and allele change.
              </li>
              <li>
                <span className="font-medium text-fg">An rsID</span> — the
                standard public identifier for a known variant.
              </li>
            </ul>
            <p className="mt-4 text-sm leading-relaxed text-muted">
              Each search returns identity, population context, Indian and global
              evidence side by side, allele frequency differences, research
              interpretation, literature, and the provenance and limits of every
              figure shown.{" "}
              <Link href="/learn-genomics" className="font-medium text-fg underline">
                New to these terms?
              </Link>
            </p>
          </Card>

          <div>
            <h2 className="mb-3 text-base font-semibold">
              How to read a result
            </h2>
            <IllustrativeComparison />
          </div>
        </div>
      )}

      {result && <ResultView result={result} />}
    </div>
  );
}
