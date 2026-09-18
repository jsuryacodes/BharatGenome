import Link from "next/link";
import { LADDER } from "./ladder";

/** Ties the educational material back to the actual product workflow.
 *  Every href is a LADDER id, so every anchor resolves on this page. */
export function ConceptFlow() {
  return (
    <div className="rounded-xl border border-border bg-surface p-5">
      <ol className="relative space-y-0">
        {/* drawn connector */}
        <span
          aria-hidden
          className="absolute left-[1.05rem] top-4 bottom-8 w-px bg-gradient-to-b from-accent/50 via-border to-global/50"
        />
        {LADDER.map((step, i) => (
          <li key={step.id} className="relative">
            <Link
              href={`#${step.id}`}
              className="group flex flex-wrap items-baseline gap-x-3 gap-y-0.5 rounded-lg py-2 pl-9 pr-3 transition-colors hover:bg-bg"
            >
              <span
                aria-hidden
                className="absolute left-[0.55rem] top-3 flex h-4 w-4 items-center justify-center rounded-full border border-border bg-surface text-[9px] tabular-nums text-muted transition-colors group-hover:border-accent group-hover:bg-accent-soft group-hover:text-accent"
              >
                {i + 1}
              </span>
              <span className="font-semibold transition-colors group-hover:text-accent">
                {step.label}
              </span>
              <span className="text-sm text-muted">{step.note}</span>
            </Link>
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
