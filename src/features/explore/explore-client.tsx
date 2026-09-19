"use client";

import { useState } from "react";
import Link from "next/link";
import { Callout } from "@/components/ui";
import { Reveal } from "@/components/reveal";
import { SearchBar } from "@/features/genomic-search/search-bar";
import { ApiError, api, type AnalyzeProgress } from "@/lib/api";
import type { AnalyzeResponse, QueryKind } from "@/lib/types";
import { ResultAnatomy } from "./result-anatomy";
import { ResultView } from "./result-view";

/**
 * Run the comparison over the progress stream, falling back to the plain POST
 * if the stream never delivers a result.
 *
 * A pipeline failure (502) is reported as-is: re-running it would only fail
 * again, more slowly. A dropped or blocked stream is a transport problem, and
 * the comparison itself is still perfectly answerable over POST — the page
 * just loses the step-by-step reporting for that run.
 */
async function runComparison(
  query: string,
  kind: QueryKind,
  onProgress: (progress: AnalyzeProgress) => void,
): Promise<AnalyzeResponse> {
  try {
    return await api.analyzeStream({ query, kind }, onProgress);
  } catch (e) {
    if (e instanceof ApiError && e.status === 0) {
      return api.analyze({ query, kind });
    }
    throw e;
  }
}

export function ExploreClient() {
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [progress, setProgress] = useState<AnalyzeProgress | null>(null);

  async function search(query: string, kind: QueryKind) {
    setPending(true);
    setProgress(null);
    setError(null);
    try {
      setResult(await runComparison(query, kind, setProgress));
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
      <SearchBar onSearch={search} pending={pending} progress={progress} />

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
