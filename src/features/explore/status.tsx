import { Badge } from "@/components/ui";
import type { ProviderStatus } from "@/lib/types";

const LABELS: Record<ProviderStatus, string> = {
  ok: "Data available",
  not_configured: "Provider not configured",
  no_data: "No record found",
  unsupported_query: "Query type unsupported",
  error: "Provider error",
};

export function StatusBadge({ status }: { status: ProviderStatus }) {
  return (
    <Badge tone={status === "ok" ? "neutral" : "warn"}>{LABELS[status]}</Badge>
  );
}
