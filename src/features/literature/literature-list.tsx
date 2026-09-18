import { Card } from "@/components/ui";
import { StatusBadge } from "@/features/explore/status";
import type { LiteratureResult } from "@/lib/types";

export function LiteratureList({ literature }: { literature: LiteratureResult }) {
  if (literature.items.length === 0) {
    return (
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm font-medium">{literature.provider_id}</p>
          <StatusBadge status={literature.status} />
        </div>
        <p className="mt-2 text-sm text-muted">
          {literature.message ??
            "No papers to show. BharatGenome lists only records a configured literature provider returned."}
        </p>
      </Card>
    );
  }

  return (
    <ul className="space-y-3">
      {literature.items.map((item) => (
        <li key={item.id}>
          <Card>
            <h3 className="text-[15px] font-semibold leading-snug">
              {item.url ? (
                <a href={item.url} className="underline decoration-border hover:decoration-accent">
                  {item.title}
                </a>
              ) : (
                item.title
              )}
            </h3>
            <p className="mt-1.5 text-xs text-muted">
              {[item.authors.slice(0, 4).join(", "), item.journal, item.year]
                .filter(Boolean)
                .join(" · ")}
            </p>
            {item.summary && (
              <p className="mt-2 text-sm leading-relaxed text-muted">{item.summary}</p>
            )}
            <p className="mt-2 text-xs text-muted">
              {item.source.toUpperCase()} {item.id}
              {item.population_context && ` · matched on: ${item.population_context}`}
            </p>
          </Card>
        </li>
      ))}
    </ul>
  );
}
