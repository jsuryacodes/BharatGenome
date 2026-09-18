import { Badge, Callout, Card } from "@/components/ui";
import { IllustrativeComparison } from "@/features/population-comparison/illustrative-comparison";

/**
 * The unconnected / pre-search state of Explore.
 *
 * Deliberately a *structure* preview, not a data preview: every block below
 * describes the shape a real result will take. No block contains a genomic
 * figure, and the only numbers anywhere on this screen live inside
 * IllustrativeComparison, which labels itself as invented.
 */

const ANATOMY: { n: string; title: string; note: string; bars: number[] }[] = [
  {
    n: "01",
    title: "Identity",
    note: "What the query resolved to: gene, rsID, chromosome position, reference and alternate alleles, assembly. Unresolvable queries say so instead of guessing coordinates.",
    bars: [62, 40, 78],
  },
  {
    n: "02",
    title: "Population context",
    note: "Which populations the figures describe, and which are absent. Availability of Indian and global evidence is stated separately before anything is compared.",
    bars: [50, 70],
  },
  {
    n: "03",
    title: "Indian vs global evidence",
    note: "Each provider's own allele frequencies, sample size, and dataset version, side by side. One side missing means one side is shown as missing.",
    bars: [84, 84],
  },
  {
    n: "04",
    title: "Frequency difference",
    note: "Per-allele absolute difference, fold change, and direction — computed only when both sides supplied a value. Never imputed from one population.",
    bars: [72, 55, 45],
  },
  {
    n: "05",
    title: "Research interpretation",
    note: "A plain-language reading with an explicit confidence level and the rationale behind it. Observations and caveats are labelled separately.",
    bars: [90, 66],
  },
  {
    n: "06",
    title: "Literature",
    note: "Papers returned by a configured literature provider, with identifiers and the population context they matched on. Citations are never generated.",
    bars: [76, 58, 68],
  },
  {
    n: "07",
    title: "Provenance & limits",
    note: "Every source consulted, whether it was configured, whether it answered, and what the result cannot tell you. Timestamped at request time.",
    bars: [60, 48],
  },
];

function SkeletonBlock({ bars }: { bars: number[] }) {
  return (
    <div aria-hidden className="mt-3 space-y-2">
      {bars.map((w, i) => (
        <div
          key={i}
          className="h-2 rounded-full bg-border/70"
          style={{ width: `${w}%` }}
        />
      ))}
    </div>
  );
}

export function ResultAnatomy() {
  return (
    <div className="space-y-8">
      <Callout title="No result yet — and none will be invented">
        A result appears only when a configured genomic provider answers a
        query. No provider is connected to this deployment by default, so
        BharatGenome reports absence rather than producing a number. What
        follows is the <strong className="font-semibold text-fg">structure</strong>{" "}
        a real result will have, annotated block by block — not data.
      </Callout>

      <section aria-labelledby="anatomy-heading">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 id="anatomy-heading" className="text-lg font-semibold tracking-tight">
              Anatomy of a result
            </h2>
            <p className="mt-1 text-sm text-muted">
              Seven blocks, always in this order. Each one is either filled by a
              provider or explicitly marked unavailable.
            </p>
          </div>
          <Badge tone="warn">Preview of structure — contains no data</Badge>
        </div>

        <ol className="grid gap-4 md:grid-cols-2">
          {ANATOMY.map((s) => (
            <li key={s.n}>
              <Card className="lift h-full">
                <div className="flex items-baseline gap-3">
                  <span className="font-mono text-xs font-semibold tabular-nums text-accent">
                    {s.n}
                  </span>
                  <h3 className="text-[15px] font-semibold tracking-tight">
                    {s.title}
                  </h3>
                </div>
                <SkeletonBlock bars={s.bars} />
                <p className="mt-3 text-sm leading-relaxed text-muted">{s.note}</p>
              </Card>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="reading-heading">
        <h2 id="reading-heading" className="mb-3 text-lg font-semibold tracking-tight">
          How to read block 03
        </h2>
        <IllustrativeComparison />
      </section>
    </div>
  );
}
