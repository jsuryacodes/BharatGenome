import { IllustrativeTag } from "@/components/ui";
import type { Chapter } from "../chapters";

/**
 * The text for one chapter, floating over the 3D world.
 *
 * Kept to a term, one sentence, and one supporting line — the visualisation is
 * doing the teaching, and a paragraph beside a moving scene gets read by nobody.
 * These panels are the page's real content: they sit in document order inside
 * their own sections, so a screen reader walks the whole narrative even though
 * only one is visible at a time.
 */
export function ChapterPanel({
  chapter,
  index,
  total,
}: {
  chapter: Chapter;
  index: number;
  total: number;
}) {
  return (
    <article
      data-panel
      className="chapter-panel pointer-events-auto max-w-[27rem] rounded-2xl border border-border bg-surface/85 p-5 shadow-[0_1px_2px_rgba(0,0,0,0.04),0_18px_50px_-24px_rgba(0,0,0,0.3)] backdrop-blur-md sm:p-6"
    >
      <p className="flex flex-wrap items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.16em] text-accent">
        <span className="tabular-nums">
          {String(index + 1).padStart(2, "0")}
        </span>
        <span aria-hidden className="text-muted/60">
          /
        </span>
        <span className="tabular-nums text-muted">
          {String(total).padStart(2, "0")}
        </span>
        <span aria-hidden className="h-px w-4 bg-accent/40" />
        <span className="text-muted">{chapter.act}</span>
      </p>

      <h2 className="mt-2.5 text-balance text-[1.6rem] font-semibold leading-[1.1] tracking-tight sm:text-[2rem]">
        {chapter.term}
      </h2>

      <p className="mt-3 text-[15px] leading-relaxed">{chapter.definition}</p>

      {chapter.aside && (
        <p className="mt-3 whitespace-pre-line rounded-lg border border-border bg-bg px-3 py-2 font-mono text-[12px] leading-relaxed tracking-wide text-muted">
          {chapter.aside}
        </p>
      )}

      {chapter.why && (
        <p className="mt-3 border-t border-border pt-3 text-[13px] leading-relaxed text-muted">
          <span className="font-semibold text-fg">Why it matters — </span>
          {chapter.why}
        </p>
      )}

      {(chapter.illustrative || chapter.terms) && (
        <div className="mt-3.5 flex flex-wrap items-center gap-1.5">
          {chapter.illustrative && <IllustrativeTag />}
          {chapter.terms?.map((term) => (
            <span
              key={term}
              className="rounded-md border border-border bg-bg px-2 py-0.5 text-[11px] text-muted"
            >
              {term}
            </span>
          ))}
        </div>
      )}
    </article>
  );
}
