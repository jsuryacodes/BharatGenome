"use client";

import { CHAPTERS } from "../chapters";

/**
 * Chapter rail. Ticks only, until you are on a chapter or hovering the rail —
 * the scroll narrative stays the interaction and this stays out of its way.
 *
 * Hidden below `lg`, where the panel's own "07 / 18 · Packaging" line is the
 * position indicator and there is no room for anything else.
 */
export function ChapterNav({ active }: { active: number }) {
  return (
    <nav
      aria-label="Chapters"
      className="group pointer-events-none fixed right-3 top-1/2 z-20 hidden -translate-y-1/2 lg:block"
    >
      <ol className="flex flex-col items-end gap-[3px]">
        {CHAPTERS.map((chapter, i) => {
          const current = i === active;
          const passed = i < active;
          const first = i === 0 || CHAPTERS[i - 1].act !== chapter.act;
          return (
            <li key={chapter.id} className="flex items-center justify-end gap-2">
              <span
                className={`whitespace-nowrap text-[11px] leading-none transition-all duration-300 ${
                  current
                    ? "font-semibold text-accent opacity-100"
                    : "text-muted opacity-0 group-hover:opacity-100"
                }`}
              >
                {first && (
                  <span className="mr-1.5 text-[9px] uppercase tracking-[0.14em] text-muted/70">
                    {chapter.act}
                  </span>
                )}
                {chapter.label}
              </span>
              <a
                href={`#ch-${chapter.id}`}
                aria-current={current ? "step" : undefined}
                className="pointer-events-auto flex h-3.5 items-center"
              >
                <span className="sr-only">
                  {`Chapter ${i + 1}: ${chapter.label}`}
                </span>
                <span
                  aria-hidden
                  className={`block h-[2px] rounded-full transition-all duration-300 ${
                    current
                      ? "w-6 bg-accent"
                      : passed
                        ? "w-4 bg-accent/45"
                        : first
                          ? "w-3.5 bg-border"
                          : "w-2.5 bg-border"
                  }`}
                />
              </a>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
