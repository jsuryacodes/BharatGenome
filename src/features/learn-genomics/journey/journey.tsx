"use client";

import { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { CHAPTERS, CHAPTER_COUNT } from "./chapters";
import { useJourneyScroll, useReducedMotion } from "./timeline";
import { ChapterPanel } from "./ui/chapter-panel";
import { ChapterNav } from "./ui/chapter-nav";
import { HierarchyLadder } from "./ui/hierarchy";

/** WebGL is client-only, and there is nothing useful to prerender for it. */
const JourneyScene = dynamic(
  () => import("./scene").then((m) => ({ default: m.JourneyScene })),
  { ssr: false },
);

/**
 * The scroll-driven journey.
 *
 * Structure: one sticky, full-bleed canvas, then a stack of chapter sections
 * pulled up over it. The canvas never unmounts and never re-renders React — the
 * scroll position lives in a module singleton that the scene reads inside its
 * own animation loop (see ./timeline).
 *
 * The chapter text is real DOM, in document order, so the narrative is readable
 * with a screen reader, with CSS disabled, and with WebGL unavailable.
 */
export function LearnGenomicsJourney() {
  const wrapper = useRef<HTMLDivElement>(null);
  const stages = useRef<HTMLDivElement>(null);
  const reduced = useReducedMotion();
  const active = useJourneyScroll(wrapper, reduced);
  const [inView, setInView] = useState(true);

  // Watched on the stack of chapter sections rather than on the canvas itself:
  // the canvas is sticky, and a sticky element's own intersection says nothing
  // about whether the thing it belongs to is still on screen. Everything the
  // journey paints — the canvas, the chapter rail, the hierarchy — is switched
  // off together here, so the reference material below it is left alone and
  // costs nothing to scroll past.
  useEffect(() => {
    const node = stages.current;
    if (!node) return;
    const observer = new IntersectionObserver(
      ([entry]) => setInView(entry.isIntersecting),
      { rootMargin: "0px" },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  usePanelChoreography(wrapper, reduced);

  return (
    <div ref={wrapper} data-journey className="journey-bleed relative">
      <div
        className="pointer-events-none sticky top-0 -mb-[100svh] h-svh"
        style={{ visibility: inView ? undefined : "hidden" }}
      >
        <div aria-hidden className="journey-grid absolute inset-0" />
        <JourneyScene rendering={inView} />
        <div aria-hidden className="journey-vignette absolute inset-0" />
      </div>

      <div ref={stages} className="relative">
        {CHAPTERS.map((chapter, index) => (
          <section
            key={chapter.id}
            id={`ch-${chapter.id}`}
            data-chapter
            data-first={index === 0 ? "true" : undefined}
            style={{ ["--stage-height" as string]: `${chapter.vh}svh` }}
            className="chapter-stage relative"
          >
            <div className="chapter-anchor mx-auto flex max-w-6xl px-4 sm:px-6">
              <ChapterPanel
                chapter={chapter}
                index={index}
                total={CHAPTER_COUNT}
              />
            </div>
          </section>
        ))}
      </div>

      {/* Without scripting the stages have nothing driving them, so they
          collapse to the height of their text and the page reads as an article. */}
      <noscript>
        <style>{".chapter-stage{height:auto}.chapter-anchor{position:static;height:auto;padding:1.5rem 0}"}</style>
      </noscript>

      {/* `visibility` rather than opacity: an opacity layer would become the
          containing block for these fixed children and unpin them. */}
      <div style={{ visibility: inView ? undefined : "hidden" }}>
        <ChapterNav active={active} />
        <HierarchyLadder active={active} />
      </div>
      <ScrollCue />
    </div>
  );
}

/**
 * Cross-fades each chapter panel against its own section's scroll progress.
 *
 * Panels are sticky inside their sections, so at a chapter boundary the
 * outgoing panel is already rising out of frame while the incoming one is
 * pinned — fading both against the same scrub turns that into one move rather
 * than two. Unscrubbed and unsmoothed on purpose: text should track the finger
 * exactly, even though the 3D world is allowed to lag behind it.
 */
function usePanelChoreography(
  wrapper: React.RefObject<HTMLElement | null>,
  reduced: boolean,
) {
  useEffect(() => {
    const root = wrapper.current;
    if (!root) return;
    gsap.registerPlugin(ScrollTrigger);

    const context = gsap.context(() => {
      const sections = gsap.utils.toArray<HTMLElement>("[data-chapter]", root);
      sections.forEach((section, index) => {
        const panel = section.querySelector<HTMLElement>("[data-panel]");
        if (!panel) return;
        const lift = reduced ? 0 : 22;
        const timeline = gsap.timeline({
          scrollTrigger: {
            trigger: section,
            start: "top top",
            end: "bottom top",
            scrub: true,
          },
        });
        // The first panel is already on screen when the page loads, so it has
        // nothing to fade in from.
        if (index === 0) {
          timeline.set(panel, { opacity: 1, y: 0 });
        } else {
          timeline.fromTo(
            panel,
            { opacity: 0, y: lift },
            { opacity: 1, y: 0, duration: 0.13, ease: "power2.out" },
          );
        }
        timeline
          .to(panel, { opacity: 1, duration: 0.7 })
          .to(panel, {
            opacity: 0,
            y: -lift,
            duration: 0.17,
            ease: "power2.in",
          });
      });
    }, root);

    return () => context.revert();
  }, [wrapper, reduced]);
}

/** Fades out the moment the reader takes the hint. */
function ScrollCue() {
  const [gone, setGone] = useState(false);

  useEffect(() => {
    const onScroll = () => {
      if (window.scrollY > 120) setGone(true);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <div
      aria-hidden
      className={`pointer-events-none fixed inset-x-0 bottom-5 z-20 flex justify-center transition-opacity duration-500 ${
        gone ? "opacity-0" : "opacity-100"
      }`}
    >
      <span className="flex items-center gap-2 rounded-full border border-border bg-surface/85 px-3 py-1.5 text-[11px] font-medium uppercase tracking-[0.16em] text-muted backdrop-blur-sm">
        Scroll to begin
        <span className="anim-nudge block h-3 w-3">
          <svg viewBox="0 0 12 12" fill="none" aria-hidden>
            <path
              d="M6 1v9m0 0L2.5 6.5M6 10l3.5-3.5"
              stroke="currentColor"
              strokeWidth="1.3"
              strokeLinecap="round"
            />
          </svg>
        </span>
      </span>
    </div>
  );
}
