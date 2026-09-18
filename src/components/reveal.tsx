"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";

/** Deliberately a closed set: a bare `ElementType` resolves its props against
 *  every registered intrinsic element, including the three.js ones that
 *  @react-three/fiber adds, and collapses to `never`. */
type RevealTag = "div" | "section" | "article" | "li" | "aside";

/**
 * Fades content up the first time it enters the viewport.
 * Motion lives in globals.css (.reveal) so reduced-motion users get the
 * final state immediately with no JS-driven animation.
 */
export function Reveal({
  children,
  delay = 0,
  className = "",
  as: Tag = "div",
}: {
  children: ReactNode;
  delay?: number;
  className?: string;
  as?: RevealTag;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setShown(true);
          io.disconnect();
        }
      },
      { rootMargin: "0px 0px -12% 0px", threshold: 0.05 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  // Every allowed tag is an HTMLElement at runtime; the cast just picks one
  // concrete signature so the ref is not resolved across the whole union.
  const Component = Tag as "div";

  return (
    <Component
      ref={ref}
      data-shown={shown}
      className={`reveal ${className}`}
      style={{ transitionDelay: `${delay}ms` }}
    >
      {children}
    </Component>
  );
}
