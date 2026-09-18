"use client";

import { useEffect, useState } from "react";
import { LADDER } from "./ladder";

/**
 * Progress rail for the concept ladder. Sticky column on lg, a horizontally
 * scrollable chip row below it. Scroll-spy is the only reason this is a
 * client component.
 */
export function LadderRail() {
  const [active, setActive] = useState<string>(LADDER[0].id);

  useEffect(() => {
    const els = LADDER.map((s) => document.getElementById(s.id)).filter(
      (el): el is HTMLElement => el !== null,
    );
    if (els.length === 0) return;

    const io = new IntersectionObserver(
      (entries) => {
        const hit = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0];
        if (hit) setActive(hit.target.id);
      },
      { rootMargin: "-88px 0px -55% 0px" },
    );
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);

  const activeIndex = LADDER.findIndex((s) => s.id === active);

  return (
    <>
      {/* mobile: scrollable chip row */}
      <div className="lg:hidden">
        <div className="flex gap-2 overflow-x-auto pb-2">
          {LADDER.map((step, i) => (
            <a
              key={step.id}
              href={`#${step.id}`}
              aria-current={i === activeIndex ? "true" : undefined}
              className={`shrink-0 rounded-full border px-3 py-1.5 text-xs transition-colors ${
                i === activeIndex
                  ? "border-accent/40 bg-accent-soft text-accent"
                  : "border-border bg-surface text-muted"
              }`}
            >
              <span className="tabular-nums">{i + 1}.</span> {step.label}
            </a>
          ))}
        </div>
      </div>

      {/* desktop: sticky rail */}
      <nav
        aria-label="Concept ladder"
        className="hidden lg:sticky lg:top-24 lg:block lg:self-start"
      >
        <p className="mb-3 text-xs font-semibold uppercase tracking-[0.14em] text-muted">
          The ladder
        </p>
        <ol className="relative border-l border-border">
          {LADDER.map((step, i) => {
            const done = i <= activeIndex;
            return (
              <li key={step.id} className="relative">
                <a
                  href={`#${step.id}`}
                  aria-current={i === activeIndex ? "step" : undefined}
                  className={`block py-1.5 pl-4 text-[13px] leading-snug transition-colors ${
                    i === activeIndex
                      ? "font-semibold text-accent"
                      : done
                        ? "text-fg hover:text-accent"
                        : "text-muted hover:text-fg"
                  }`}
                >
                  <span
                    aria-hidden
                    className={`absolute -left-[3px] top-2.5 h-1.5 w-1.5 rounded-full ${
                      i === activeIndex
                        ? "bg-accent ring-2 ring-accent-soft"
                        : done
                          ? "bg-accent/50"
                          : "bg-border"
                    }`}
                  />
                  {step.label}
                </a>
              </li>
            );
          })}
        </ol>
        <p className="mt-3 pl-4 text-[11px] tabular-nums text-muted">
          Step {activeIndex + 1} of {LADDER.length}
        </p>
      </nav>
    </>
  );
}
