import { AlleleFrequencyBar } from "./allele-frequency-bar";

/**
 * A teaching example — NOT genomic evidence.
 *
 * It exists to explain what "allele frequency differs between populations"
 * means to someone who has never seen a frequency table. The numbers are
 * invented for that explanation and are labelled as such everywhere they
 * appear. Real values only ever come from a configured provider.
 */
const EXAMPLE = {
  global: [
    { allele: "A", frequency: 0.8, allele_count: null, allele_number: null },
    { allele: "G", frequency: 0.2, allele_count: null, allele_number: null },
  ],
  indian: [
    { allele: "A", frequency: 0.6, allele_count: null, allele_number: null },
    { allele: "G", frequency: 0.4, allele_count: null, allele_number: null },
  ],
};

export function IllustrativeComparison() {
  return (
    <div className="rounded-xl border border-dashed border-warn/40 bg-warn-soft p-5">
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <span className="rounded-full border border-warn/30 bg-bg px-2.5 py-0.5 text-xs font-semibold text-warn">
          Illustrative example — not real data
        </span>
        <p className="text-xs text-muted">
          Made-up numbers, used only to explain how the comparison reads.
        </p>
      </div>

      <div className="grid gap-6 sm:grid-cols-2">
        <AlleleFrequencyBar
          label="Global reference population"
          sublabel="example"
          frequencies={EXAMPLE.global}
        />
        <AlleleFrequencyBar
          label="Indian population"
          sublabel="example"
          frequencies={EXAMPLE.indian}
        />
      </div>

      <div className="mt-5 space-y-2 border-t border-warn/25 pt-4 text-sm leading-relaxed text-muted">
        <p>
          <span className="font-medium text-fg">Reading it:</span> at one
          position in the DNA, some people carry an <code className="font-mono">A</code>{" "}
          and some carry a <code className="font-mono">G</code>. The bar shows how
          common each letter is in that group of people.
        </p>
        <p>
          <span className="font-medium text-fg">Why it matters:</span> here the{" "}
          <code className="font-mono">G</code> version is twice as common in the
          Indian group (40%) as the global reference suggests (20%). A study,
          risk score, or filter tuned to the global number would treat{" "}
          <code className="font-mono">G</code> as rarer than it actually is in
          that population.
        </p>
      </div>
    </div>
  );
}
