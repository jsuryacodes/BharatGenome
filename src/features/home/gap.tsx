import { Reveal } from "@/components/reveal";
import { Badge, SectionHeading } from "@/components/ui";
import { IllustrativeComparison } from "@/features/population-comparison/illustrative-comparison";

/**
 * Conceptual figure. It carries no data and no counts — it contrasts the
 * shape of "a reference built from a limited set of populations" with the
 * shape of "the diversity that reference is asked to speak for".
 */
function GapFigure() {
  const cols = 24;
  const rows = 8;
  return (
    <svg aria-hidden viewBox="0 0 400 140" className="h-auto w-full">
      {Array.from({ length: cols * rows }, (_, i) => {
        const col = i % cols;
        const row = Math.floor(i / cols);
        // A compact cluster on the left stands for the sampled populations.
        const sampled = col < 5 && row > 1 && row < 6;
        return (
          <circle
            key={i}
            cx={12 + col * 16}
            cy={14 + row * 16}
            r={sampled ? 5 : 4}
            fill={sampled ? "var(--global)" : "var(--accent)"}
            fillOpacity={sampled ? 1 : 0.16}
          />
        );
      })}
      <rect
        x="4"
        y="38"
        width="84"
        height="68"
        rx="8"
        fill="none"
        stroke="var(--global)"
        strokeDasharray="4 4"
      />
    </svg>
  );
}

export function TheGap() {
  return (
    <section className="space-y-6">
      <Reveal>
        <SectionHeading
          eyebrow="The gap"
          title="A reference is asked to speak for far more diversity than built it"
          lead="Nothing here is a criticism of those datasets — they are foundational. The problem starts when their numbers are reused as though they described every population."
        />
      </Reveal>

      <Reveal delay={80}>
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <figure className="rounded-xl border border-dashed border-border bg-surface p-5">
            <figcaption className="mb-4 flex flex-wrap items-center gap-2">
              <Badge tone="warn">Conceptual — not data</Badge>
              <span className="text-xs text-muted">
                Shape of the problem, not a measurement of it.
              </span>
            </figcaption>
            <GapFigure />
            <div className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-xs text-muted">
              <span className="flex items-center gap-2">
                <span aria-hidden className="h-2.5 w-2.5 rounded-full bg-global" />
                populations the reference was built from
              </span>
              <span className="flex items-center gap-2">
                <span
                  aria-hidden
                  className="h-2.5 w-2.5 rounded-full bg-accent opacity-25"
                />
                diversity it is asked to represent
              </span>
            </div>
          </figure>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-1">
            <div className="lift rounded-xl border border-border bg-surface p-5">
              <h3 className="text-base font-semibold">
                A frequency is only true of the group it came from
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-muted">
                How common a DNA variant is differs between populations. Read a
                global average as if it described an Indian population and the
                number can be materially off.
              </p>
            </div>
            <div className="lift rounded-xl border border-border bg-surface p-5">
              <h3 className="text-base font-semibold">
                The error travels downstream
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-muted">
                Variant filtering, reference panels, imputation, association
                studies, and risk scores all inherit the population they were
                built on. Findings do not automatically transfer.
              </p>
            </div>
          </div>
        </div>
      </Reveal>

      <Reveal delay={120} className="space-y-4">
        <h3 className="text-lg font-semibold tracking-tight">
          What that difference looks like on one position
        </h3>
        <IllustrativeComparison />
      </Reveal>
    </section>
  );
}
