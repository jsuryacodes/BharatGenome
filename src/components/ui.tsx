import type { ReactNode } from "react";

export function Card({
  children,
  className = "",
  interactive = false,
}: {
  children: ReactNode;
  className?: string;
  /** Adds the shared hover-lift treatment used on grids of cards. */
  interactive?: boolean;
}) {
  return (
    <div
      className={`rounded-2xl border border-border bg-surface p-5 sm:p-6 ${
        interactive ? "lift" : ""
      } ${className}`}
    >
      {children}
    </div>
  );
}

export function Badge({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: "neutral" | "indian" | "global" | "warn";
}) {
  const tones = {
    neutral: "bg-bg text-muted border-border",
    indian: "bg-accent-soft text-accent border-accent/25",
    global: "bg-global-soft text-global border-global/25",
    warn: "bg-warn-soft text-warn border-warn/30",
  } as const;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${tones[tone]}`}
    >
      {children}
    </span>
  );
}

export function SectionHeading({
  eyebrow,
  title,
  lead,
  align = "left",
  level = 2,
}: {
  eyebrow?: string;
  title: string;
  lead?: string;
  align?: "left" | "center";
  /** Use 1 for the page's own title, so every page has exactly one h1. */
  level?: 1 | 2;
}) {
  const Title = level === 1 ? "h1" : "h2";
  return (
    <div className={align === "center" ? "mx-auto max-w-2xl text-center" : "max-w-2xl"}>
      {eyebrow && (
        <p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.16em] text-accent">
          {align === "left" && (
            <span aria-hidden className="h-px w-6 bg-accent/50" />
          )}
          {eyebrow}
        </p>
      )}
      <Title
        className={
          level === 1
            ? "text-balance text-[2rem] font-semibold leading-[1.08] tracking-tight sm:text-[2.7rem]"
            : "text-balance text-2xl font-semibold tracking-tight sm:text-3xl"
        }
      >
        {title}
      </Title>
      {lead && (
        <p className="mt-3 text-[15px] leading-relaxed text-muted sm:text-base">
          {lead}
        </p>
      )}
    </div>
  );
}

export function Callout({
  tone = "warn",
  title,
  children,
}: {
  tone?: "warn" | "neutral";
  title?: string;
  children: ReactNode;
}) {
  const cls =
    tone === "warn" ? "border-warn/30 bg-warn-soft" : "border-border bg-surface";
  return (
    <div className={`rounded-2xl border p-4 text-sm leading-relaxed sm:p-5 ${cls}`}>
      {title && <p className="mb-1 font-semibold">{title}</p>}
      <div className="text-muted">{children}</div>
    </div>
  );
}

/** Small labelled figure used across comparison + methodology surfaces. */
export function Stat({
  label,
  value,
  hint,
}: {
  label: string;
  value: ReactNode;
  hint?: string;
}) {
  return (
    <div className="rounded-xl border border-border bg-bg px-4 py-3">
      <p className="text-xs uppercase tracking-wide text-muted">{label}</p>
      <p className="mt-1 text-xl font-semibold tabular-nums sm:text-2xl">{value}</p>
      {hint && <p className="mt-0.5 text-xs text-muted">{hint}</p>}
    </div>
  );
}

/** Marks any conceptual/teaching visual so it is never mistaken for data. */
export function IllustrativeTag({ children }: { children?: ReactNode }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-warn/30 bg-bg px-2.5 py-0.5 text-xs font-semibold text-warn">
      <span aria-hidden>▲</span>
      {children ?? "Illustrative — not real data"}
    </span>
  );
}
