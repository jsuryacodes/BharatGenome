import { Badge, Callout, Card } from "@/components/ui";
import { IllustrativeComparison } from "@/features/population-comparison/illustrative-comparison";
import { ANATOMY } from "./report-pdf";
import { ReportPanel } from "./report-panel";

/**
 * The unconnected / pre-search state of Explore.
 *
 * Deliberately a *structure* preview, not a data preview: every block below
 * describes the shape a real result will take. No block contains a genomic
 * figure, and the only numbers anywhere on this screen live inside
 * IllustrativeComparison, which labels itself as invented. The PDF export from
 * this state carries the same structure and the same absence of data.
 */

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

      <ReportPanel
        title="Anatomy of a result"
        lead="Seven blocks, always in this order. Each one is either filled by a provider or explicitly marked unavailable."
        badge={<Badge tone="warn">Preview of structure — contains no data</Badge>}
        result={null}
      >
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
      </ReportPanel>

      <section aria-labelledby="reading-heading">
        <h2 id="reading-heading" className="mb-3 text-lg font-semibold tracking-tight">
          How to read block 03
        </h2>
        <IllustrativeComparison />
      </section>
    </div>
  );
}
