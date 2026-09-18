import type { ReactNode } from "react";
import { Reveal } from "@/components/reveal";
import { SectionHeading } from "@/components/ui";

/* --- Tiny decorative figures, one per beat ---------------------------- */

const BASES = ["A", "T", "G", "C", "A", "G", "C", "T", "A", "C", "G", "T"];

function SequenceStrip({ variantAt }: { variantAt?: number }) {
  return (
    <svg aria-hidden viewBox="0 0 320 44" className="h-auto w-full">
      {BASES.map((b, i) => {
        const isVariant = i === variantAt;
        return (
          <g key={`${b}-${i}`}>
            <rect
              x={i * 26 + 2}
              y={10}
              width={22}
              height={24}
              rx={4}
              fill={isVariant ? "var(--accent)" : "var(--bg-deep)"}
              stroke={isVariant ? "var(--accent)" : "var(--border)"}
            />
            <text
              x={i * 26 + 13}
              y={27}
              textAnchor="middle"
              fontSize="11"
              fontFamily="var(--font-mono), monospace"
              fill={isVariant ? "#fff" : "var(--muted)"}
            >
              {isVariant ? "G" : b}
            </text>
          </g>
        );
      })}
      {variantAt !== undefined && (
        <path
          d={`M${variantAt * 26 + 13} 6 l-4 -5 h8 z`}
          fill="var(--accent)"
          className="anim-pulse-soft"
        />
      )}
    </svg>
  );
}

function ReferenceRule() {
  return (
    <svg aria-hidden viewBox="0 0 320 60" className="h-auto w-full">
      <line x1="8" y1="22" x2="312" y2="22" stroke="var(--global)" strokeWidth="2" />
      {Array.from({ length: 13 }, (_, i) => (
        <line
          key={i}
          x1={8 + i * 25.3}
          y1="16"
          x2={8 + i * 25.3}
          y2="28"
          stroke="var(--global)"
          strokeOpacity="0.4"
        />
      ))}
      <text x="8" y="48" fontSize="10" fill="var(--muted)">
        reference coordinate
      </text>
      <circle cx="160" cy="22" r="5" fill="var(--accent)" />
      <line x1="160" y1="22" x2="160" y2="40" stroke="var(--accent)" strokeDasharray="3 3" />
    </svg>
  );
}

function SampleVsWhole() {
  return (
    <svg aria-hidden viewBox="0 0 320 70" className="h-auto w-full">
      {Array.from({ length: 60 }, (_, i) => {
        const col = i % 20;
        const row = Math.floor(i / 20);
        const sampled = col < 4;
        return (
          <circle
            key={i}
            cx={12 + col * 15.5}
            cy={16 + row * 19}
            r={sampled ? 5 : 4}
            fill={sampled ? "var(--global)" : "var(--muted)"}
            fillOpacity={sampled ? 0.95 : 0.22}
          />
        );
      })}
    </svg>
  );
}

function StructuredDiversity() {
  return (
    <svg aria-hidden viewBox="0 0 320 70" className="h-auto w-full">
      {[
        [48, 34, 22],
        [104, 26, 15],
        [150, 44, 18],
        [206, 30, 20],
        [258, 40, 14],
        [296, 24, 10],
      ].map(([cx, cy, r], i) => (
        <circle
          key={i}
          cx={cx}
          cy={cy}
          r={r}
          fill="var(--accent)"
          fillOpacity={0.1 + i * 0.03}
          stroke="var(--accent)"
          strokeOpacity="0.45"
        />
      ))}
      <line
        x1="8"
        y1="62"
        x2="312"
        y2="62"
        stroke="var(--border)"
        strokeWidth="1"
      />
    </svg>
  );
}

/* --- The narrative ----------------------------------------------------- */

const BEATS: {
  label: string;
  title: string;
  body: string;
  figure: ReactNode;
}[] = [
  {
    label: "Genome",
    title: "A genome is a sequence of letters",
    body: "Your DNA is written in four bases — A, T, G and C — read in order along each chromosome. Nearly all of that sequence is shared by every person alive.",
    figure: <SequenceStrip />,
  },
  {
    label: "Variation",
    title: "The interesting part is where we differ",
    body: "At some positions, different people carry different letters. Each version is an allele, and how common each allele is in a group of people is its allele frequency.",
    figure: <SequenceStrip variantAt={5} />,
  },
  {
    label: "Reference genome",
    title: "Everything is measured against a reference",
    body: "Genomics compares a sample against shared reference resources: a coordinate system, plus frequency databases that say how common each variant is. Those databases are how a variant gets called common or rare.",
    figure: <ReferenceRule />,
  },
  {
    label: "The representation gap",
    title: "A reference is a sample, not a census",
    body: "Reference genomic resources were historically built from a limited set of populations. When a frequency drawn from those populations is read as if it described everyone, the number can be materially off for a population that was never in the sample.",
    figure: <SampleVsWhole />,
  },
  {
    label: "Why India",
    title: "Over 1.4 billion people, and deep internal structure",
    body: "India is roughly a fifth of humanity, and its diversity is highly structured rather than uniform. A single \"Indian\" average is already a simplification — and a global average is a further one.",
    figure: <StructuredDiversity />,
  },
];

export function Story() {
  return (
    <section className="space-y-8">
      <Reveal>
        <SectionHeading
          eyebrow="The story"
          title="From a sequence of letters to a representation problem"
          lead="Five steps, no prior genomics needed. Each one is a plain-language idea that the next one builds on."
        />
      </Reveal>

      <div className="grid gap-8 lg:grid-cols-[180px_minmax(0,1fr)] lg:gap-12">
        {/* Step rail — desktop only, sticky alongside the narrative. */}
        <nav aria-label="Story steps" className="hidden lg:block">
          <ol className="sticky top-24 space-y-3 text-sm">
            {BEATS.map((b, i) => (
              <li key={b.label} className="flex items-baseline gap-3">
                <span className="font-mono text-xs text-accent">
                  {String(i + 1).padStart(2, "0")}
                </span>
                <span className="text-muted">{b.label}</span>
              </li>
            ))}
          </ol>
        </nav>

        <ol className="min-w-0 space-y-4">
          {BEATS.map((b, i) => (
            <Reveal key={b.label} as="li" delay={i * 60}>
              <article className="lift rounded-xl border border-border bg-surface p-5 sm:p-6">
                <div className="flex flex-wrap items-center gap-3">
                  <span className="font-mono text-xs text-accent">
                    {String(i + 1).padStart(2, "0")}
                  </span>
                  <span className="text-xs font-semibold uppercase tracking-[0.14em] text-muted">
                    {b.label}
                  </span>
                </div>
                <h3 className="mt-2 text-lg font-semibold tracking-tight sm:text-xl">
                  {b.title}
                </h3>
                <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted">
                  {b.body}
                </p>
                <div className="mt-4 overflow-hidden rounded-lg border border-border bg-bg p-3">
                  {b.figure}
                </div>
              </article>
            </Reveal>
          ))}
        </ol>
      </div>
    </section>
  );
}
