const BOXES: {
  x: number;
  y: number;
  title: string;
  sub: string;
  tone: "neutral" | "accent" | "global";
}[] = [
  { x: 6, y: 77, title: "Query", sub: "gene / variant / rsID", tone: "neutral" },
  { x: 146, y: 77, title: "Resolve", sub: "identity + coordinates", tone: "neutral" },
  { x: 286, y: 28, title: "Indian provider", sub: "frequencies, n, version", tone: "accent" },
  { x: 286, y: 126, title: "Global provider", sub: "frequencies, n, version", tone: "global" },
  { x: 426, y: 77, title: "Compare", sub: "only if both answered", tone: "neutral" },
  { x: 566, y: 77, title: "Report", sub: "confidence + provenance", tone: "neutral" },
];

const W = 110;
const H = 46;

const STROKE = {
  neutral: "var(--border)",
  accent: "var(--accent)",
  global: "var(--global)",
} as const;

const PATHS = [
  "M116 100 H146",
  "M256 100 H271 V51 H286",
  "M256 100 H271 V149 H286",
  "M396 51 H411 V100 H426",
  "M396 149 H411 V100 H426",
  "M536 100 H566",
];

/**
 * Conceptual pipeline. Structural only — it carries no figures and is not
 * derived from any dataset.
 */
export function PipelineDiagram() {
  return (
    <figure className="m-0">
      <div className="-mx-1 overflow-x-auto px-1 pb-1">
        <svg
          viewBox="0 0 690 200"
          role="img"
          aria-label="Pipeline: a query is resolved to an identity, sent independently to an Indian population provider and a global reference provider, compared only when both answered, then reported with confidence and provenance."
          className="h-auto w-full min-w-[620px] max-w-[690px]"
        >
          {PATHS.map((d) => (
            <path
              key={d}
              d={d}
              fill="none"
              stroke="var(--border)"
              strokeWidth="1.5"
              strokeLinecap="round"
            />
          ))}
          {BOXES.map((b) => (
            <g key={b.title}>
              <rect
                x={b.x}
                y={b.y}
                width={W}
                height={H}
                rx="10"
                fill="var(--surface)"
                stroke={STROKE[b.tone]}
                strokeWidth={b.tone === "neutral" ? 1.25 : 1.75}
              />
              <text
                x={b.x + W / 2}
                y={b.y + 20}
                textAnchor="middle"
                fontSize="13"
                fontWeight="600"
                fill="var(--fg)"
              >
                {b.title}
              </text>
              <text
                x={b.x + W / 2}
                y={b.y + 34}
                textAnchor="middle"
                fontSize="10"
                fill="var(--muted)"
              >
                {b.sub}
              </text>
            </g>
          ))}
        </svg>
      </div>
      <figcaption className="mt-3 text-xs leading-relaxed text-muted">
        Providers are queried independently with the same resolved identity. The
        comparison step is skipped entirely when either side returns nothing —
        there is no path in this diagram that produces a number without a
        provider.
      </figcaption>
    </figure>
  );
}
