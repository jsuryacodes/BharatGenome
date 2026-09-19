import { Badge, Card } from "@/components/ui";
import { serverApiBaseUrl } from "@/lib/api";
import type { HealthResponse } from "@/lib/types";

/** Health keys are stable source ids; this is what each one contributes. */
const KIND_LABEL: Record<string, string> = {
  genomeindia: "Indian population",
  indigen: "Indian population",
  csir_alu: "Indian population",
  "1000genomes": "Global reference",
  gnomad: "Global reference",
  pubmed: "Literature",
  recoder: "Query normalisation",
  mygene: "Query normalisation",
};

/**
 * Live provider status, read on the server at request time.
 *
 * Deliberately shown on the methodology page: what is and is not connected is
 * part of the method, not a detail to hide.
 */
export async function ProviderStatusTable() {
  let health: HealthResponse | null = null;
  try {
    const res = await fetch(`${serverApiBaseUrl()}/api/health`, {
      cache: "no-store",
    });
    if (res.ok) health = (await res.json()) as HealthResponse;
  } catch {
    health = null;
  }

  if (!health) {
    return (
      <Card>
        <p className="text-sm text-muted">
          The BharatGenome API could not be reached from this page, so live
          provider status is unavailable. The provider set is listed in{" "}
          <code className="font-mono text-xs">docs/data-providers.md</code>.
        </p>
      </Card>
    );
  }

  return (
    <Card>
      <p className="text-sm text-muted">
        Reachability is probed live from{" "}
        <code className="font-mono text-xs">/api/health</code> each time this
        page loads. A source that is down is reported as unavailable in every
        result, never as &ldquo;variant absent&rdquo;.
      </p>
      {health.warning && (
        <p className="mt-2 text-sm text-warn">{health.warning}</p>
      )}
      <ul className="mt-4 space-y-3">
        {health.checks.map((c) => (
          <li
            key={c.key}
            className="flex flex-wrap items-start justify-between gap-3 border-b border-border pb-3 last:border-0 last:pb-0"
          >
            <span className="max-w-lg">
              <span className="font-medium">{c.source}</span>
              <span className="block text-xs text-muted">
                {KIND_LABEL[c.key] ?? "Source"}
              </span>
            </span>
            <Badge tone={c.up ? "neutral" : "warn"}>
              {c.up ? "reachable" : "unavailable"}
            </Badge>
          </li>
        ))}
      </ul>
    </Card>
  );
}
