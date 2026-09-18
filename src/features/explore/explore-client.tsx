"use client";

import { useState } from "react";
import Link from "next/link";
import { Callout } from "@/components/ui";
import { Reveal } from "@/components/reveal";
import { SearchBar } from "@/features/genomic-search/search-bar";
import { ApiError, api } from "@/lib/api";
import type { AnalyzeResponse, QueryKind } from "@/lib/types";
import { ResultAnatomy } from "./result-anatomy";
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

      {error && (
        <Callout title="Comparison could not run">
          {error}{" "}
          <span className="block mt-1">
            Nothing is shown in place of the missing result — no cached,
            estimated, or example figure is substituted.
          </span>
        </Callout>
      )}

      {!result && !error && (
        <Reveal as="section">
          <ResultAnatomy />
          <p className="mt-6 text-sm leading-relaxed text-muted">
            Unfamiliar with allele frequencies, rsIDs, or population aggregates?{" "}
            <Link href="/learn-genomics" className="font-medium text-fg underline">
              Start with Learn Genomics
            </Link>
            , or read the{" "}
            <Link href="/methodology" className="font-medium text-fg underline">
              methodology
            </Link>{" "}
            for how each block is computed.
          </p>
        </Reveal>
      )}

      {result && <ResultView result={result} />}
    </div>
  );
}
