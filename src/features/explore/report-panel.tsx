"use client";

import type { ReactNode } from "react";
import type { AnalyzeResponse } from "@/lib/types";
import { downloadReportPdf } from "./report-pdf";

/**
 * The bordered enclosure around the seven result blocks, with the PDF export.
 *
 * The same panel wraps both states of Explore: before a search it encloses the
 * structure preview and exports that structure, and after a search it encloses
 * the filled result and exports it. Passing the live `result` through means the
 * download always matches what is on screen.
 */
export function ReportPanel({
  title,
  lead,
  badge,
  result,
  children,
}: {
  title: string;
  lead: string;
  badge?: ReactNode;
  /** null before a query has returned — exports the structure instead. */
  result: AnalyzeResponse | null;
  children: ReactNode;
}) {
  return (
    <section
      aria-labelledby="report-panel-heading"
      className="rounded-2xl border border-border bg-bg-deep/50 p-4 sm:p-6"
    >
      <header className="mb-5 flex flex-wrap items-start justify-between gap-x-4 gap-y-3 border-b border-border pb-4">
        <div className="min-w-0">
          <h2
            id="report-panel-heading"
            className="text-lg font-semibold tracking-tight"
          >
            {title}
          </h2>
          <p className="mt-1 max-w-xl text-sm leading-relaxed text-muted">{lead}</p>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          {badge}
          <button
            type="button"
            onClick={() => downloadReportPdf(result)}
            className="inline-flex items-center gap-2 rounded-xl border border-border bg-surface px-3.5 py-2 text-sm font-medium transition-colors hover:border-accent/50 hover:text-accent"
          >
            <svg
              aria-hidden
              viewBox="0 0 16 16"
              className="h-3.5 w-3.5"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.6"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M8 1.5v8.5M4.5 7 8 10.5 11.5 7M2 13.5h12" />
            </svg>
            Download PDF
          </button>
        </div>
      </header>
      {children}
    </section>
  );
}
