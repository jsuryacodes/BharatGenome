"use client";

import { useEffect, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { CHAPTER_COUNT } from "./chapters";

/**
 * Scroll state for the journey, in *chapter units*: `3.5` means halfway
 * through chapter index 3. Measuring in chapter units rather than pixels or a
 * single 0..1 fraction is what lets each chapter have its own scroll length
 * without distorting the choreography.
 *
 * This is a module singleton on purpose. There is exactly one journey per page,
 * it is written ~60 times a second, and every reader is inside a `useFrame`
 * loop that must not re-render React. A context would add a provider and a
 * bridge across the R3F reconciler for no benefit.
 */
export interface Timeline {
  /** Eased position, for the 3D world. Lags the finger by ~0.4s. */
  t: number;
  /** Exact position, for DOM that must track the finger. */
  raw: number;
  /** 0..1 across the whole journey. */
  progress: number;
  /** True when the user asked for reduced motion. */
  reduced: boolean;
}

export const timeline: Timeline = { t: 0, raw: 0, progress: 0, reduced: false };

/** Local progress 0..1 of the chapter at `index`, from the eased position. */
export function chapterProgress(index: number): number {
  return Math.min(1, Math.max(0, timeline.t - index));
}

/**
 * Eased 0..1 ramp across an arbitrary window of the journey, in chapter units.
 * The building block for every scroll-driven animation in the scene: a beat
 * that runs from chapter 2.4 to chapter 3.1 is `span(2.4, 3.1)`.
 */
export function span(from: number, to: number): number {
  const p = (timeline.t - from) / (to - from);
  return p <= 0 ? 0 : p >= 1 ? 1 : p * p * (3 - 2 * p);
}

/** Linear version of `span`, for values that must not ease (e.g. counters). */
export function ramp(from: number, to: number): number {
  const p = (timeline.t - from) / (to - from);
  return p <= 0 ? 0 : p >= 1 ? 1 : p;
}

/** Symmetric 0→1→0 window, for things that appear and leave again. */
export function pulse(from: number, to: number, fade = 0.35): number {
  return Math.min(span(from, from + fade), 1 - span(to - fade, to));
}

let registered = false;

/**
 * Measures the chapter sections, keeps `timeline` up to date, and returns the
 * active chapter index as React state (which changes at most once per chapter,
 * not once per frame).
 */
export function useJourneyScroll(
  wrapper: React.RefObject<HTMLElement | null>,
  reduced: boolean,
): number {
  const [active, setActive] = useState(0);

  useEffect(() => {
    const el = wrapper.current;
    if (!el) return;

    if (!registered) {
      gsap.registerPlugin(ScrollTrigger);
      registered = true;
    }

    timeline.reduced = reduced;

    /** Absolute document offset and pixel length of every chapter stage. */
    let bounds: { start: number; len: number }[] = [];

    const measure = () => {
      const sections = Array.from(
        el.querySelectorAll<HTMLElement>("[data-chapter]"),
      );
      const pageY = window.scrollY;
      bounds = sections.map((section) => ({
        start: section.getBoundingClientRect().top + pageY,
        len: Math.max(1, section.offsetHeight),
      }));
    };

    /** Scroll offset → position in chapter units. */
    const toT = (scroll: number) => {
      if (bounds.length === 0) return 0;
      const last = bounds.length - 1;
      if (scroll <= bounds[0].start) return 0;
      for (let i = 0; i < bounds.length; i++) {
        const b = bounds[i];
        if (scroll < b.start + b.len) {
          return i + (scroll - b.start) / b.len;
        }
      }
      return last;
    };

    // `quickTo` is a single reusable tween that is retargeted on every scroll
    // event — the cheap way to chase a value without allocating tweens.
    const ease = gsap.quickTo(timeline, "t", {
      duration: 0.45,
      ease: "power3.out",
    });

    const trigger = ScrollTrigger.create({
      trigger: el,
      start: "top top",
      end: "bottom bottom",
      onRefresh: (self) => {
        measure();
        update(self.scroll());
      },
      onUpdate: (self) => update(self.scroll()),
    });

    function update(scroll: number) {
      // Clamped to CHAPTER_COUNT, not CHAPTER_COUNT - 1: the last chapter runs
      // from 17 to 18 like every other one, and the camera needs to reach the
      // outro pose that sits past it.
      const t = Math.min(CHAPTER_COUNT, toT(scroll));
      timeline.raw = t;
      timeline.progress = CHAPTER_COUNT > 1 ? t / (CHAPTER_COUNT - 1) : 0;
      // Reduced motion gets discrete chapter states instead of a continuous
      // fly-through: the scene resolves to one held state per chapter. The
      // offset lands late enough in the chapter for its beats to have played
      // out, and early enough not to be mid-handoff into the next one.
      if (reduced) timeline.t = Math.floor(t) + 0.62;
      else ease(t);
      setActive((prev) => {
        // Floor, not round: the rail and the hierarchy must name the chapter
        // whose panel is actually on screen.
        const next = Math.min(CHAPTER_COUNT - 1, Math.max(0, Math.floor(t)));
        return next === prev ? prev : next;
      });
    }

    measure();
    update(window.scrollY);

    return () => {
      trigger.kill();
      gsap.killTweensOf(timeline);
    };
  }, [wrapper, reduced]);

  return active;
}

/** `prefers-reduced-motion`, kept live so toggling the OS setting is honoured. */
export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setReduced(mq.matches);
    sync();
    mq.addEventListener("change", sync);
    return () => mq.removeEventListener("change", sync);
  }, []);
  return reduced;
}

/** True while the eased position sits inside a window, with a little margin.
 *  Acts use it to switch their whole group off when they are off stage. */
export function within(from: number, to: number, margin = 0.05): boolean {
  return timeline.t > from - margin && timeline.t < to + margin;
}
