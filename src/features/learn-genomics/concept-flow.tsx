import Link from "next/link";

const FLOW = [
  { label: "DNA", href: "#dna", note: "the instructions" },
  { label: "Gene", href: "#gene", note: "a stretch with a job" },
  { label: "Variant", href: "#variant", note: "where people differ" },
  { label: "Population", href: "#population", note: "whom we measured" },
  { label: "Reference data", href: "#reference-panel", note: "what research leans on" },
  {
    label: "Global vs Indian comparison",
    href: "#population-representation",
    note: "the gap, quantified",
  },
  { label: "Evidence", href: "#transferability", note: "literature and confidence" },
  { label: "Research insight", href: "#approach", note: "something you can act on" },
];

/** Ties the educational material back to the actual product workflow. */
export function ConceptFlow() {
  return (
    <div className="rounded-xl border border-border bg-surface p-5">
      <ol className="space-y-0">
        {FLOW.map((step, i) => (
          <li key={step.label}>
            <Link
              href={step.href}
              className="flex flex-wrap items-baseline gap-x-3 rounded-lg px-3 py-2 transition-colors hover:bg-bg"
            >
              <span className="text-xs tabular-nums text-muted">
                {String(i + 1).padStart(2, "0")}
              </span>
              <span className="font-semibold">{step.label}</span>
              <span className="text-sm text-muted">{step.note}</span>
            </Link>
            {i < FLOW.length - 1 && (
              <span
                aria-hidden
                className="ml-[1.35rem] block h-3 w-px bg-border"
              />
            )}
          </li>
        ))}
      </ol>
      <p className="mt-4 border-t border-border pt-4 text-sm leading-relaxed text-muted">
        That last step is what{" "}
        <Link href="/explore" className="font-medium text-fg underline">
          Explore
        </Link>{" "}
        produces for a gene, variant, or rsID you care about.
      </p>
    </div>
  );
}
