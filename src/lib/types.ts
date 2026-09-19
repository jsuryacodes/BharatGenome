/**
 * Shared BharatGenome domain contract.
 *
 * These types mirror the Pydantic schemas in `backend/app/schemas.py` one-for-one.
 * Change both together — they are the contract between the frontend and every
 * genomic / literature provider a teammate plugs in later.
 */

export type QueryKind = "gene" | "variant" | "rsid" | "auto";

export interface AnalyzeRequest {
  query: string;
  kind?: QueryKind;
}

/** Why a provider returned nothing, so the UI never has to guess. */
export type ProviderStatus =
  | "ok"
  | "not_configured"
  | "no_data"
  | "unsupported_query"
  | "error";

/** For a gene: the variant heading the India-vs-Europe ranking. */
export interface LeadVariant {
  rsid: string | null;
  chromosome: string | null;
  position: number | null;
  reference_allele: string | null;
  alternate_allele: string | null;
  consequence: string | null;
  clinvar: string | null;
  india_frequency: number | null;
  european_frequency: number | null;
  /** Why this variant was chosen, in one sentence. */
  reason: string;
}

export interface GenomicIdentity {
  resolved_query: string;
  /** What the resolver decided the query is; a genomic range reads as "region". */
  kind: Exclude<QueryKind, "auto"> | "region";
  gene_symbol: string | null;
  gene_name: string | null;
  rsid: string | null;
  chromosome: string | null;
  position: number | null;
  /** Last base of a gene or region; null for a single variant. */
  end: number | null;
  reference_allele: string | null;
  alternate_alleles: string[];
  assembly: string | null;
  /** Variants the Indian catalogue holds inside a gene or region. */
  variant_count: number | null;
  lead_variant: LeadVariant | null;
  status: ProviderStatus;
  message: string | null;
}

export interface AlleleFrequency {
  allele: string;
  /** 0–1. Null when the provider knows the allele but not its frequency. */
  frequency: number | null;
  allele_count: number | null;
  allele_number: number | null;
}

/** One population's view of the query, from exactly one provider. */
export interface PopulationEvidence {
  provider_id: string;
  provider_label: string;
  population_label: string;
  population_scope: "indian" | "global" | "other";
  dataset_version: string | null;
  sample_size: number | null;
  frequencies: AlleleFrequency[];
  status: ProviderStatus;
  message: string | null;
}

export interface AlleleFrequencyDelta {
  allele: string;
  indian_frequency: number | null;
  global_frequency: number | null;
  /** |indian - global|, null if either side is missing. */
  absolute_difference: number | null;
  fold_change: number | null;
  direction: "higher_in_indian" | "higher_in_global" | "similar" | "unknown";
  /** What the row is: consequence, protein change, ClinVar statement. */
  note: string | null;
}

/** One population's frequency for the allele an AlleleProfile describes. */
export interface PopulationFrequency {
  population: string;
  group: "india" | "diaspora" | "global" | "continental";
  source: string;
  /** Null when the source did not answer; never a stand-in zero. */
  frequency: number | null;
  allele_count: number | null;
  allele_number: number | null;
  status: ProviderStatus;
  note: string | null;
}

/** One allele's frequency in every population a source reported it for. */
export interface AlleleProfile {
  variant: string;
  allele: string;
  basis: string;
  rows: PopulationFrequency[];
}

/**
 * One named population on one side of the comparison, and its state.
 *
 * Three yes/no cells said that evidence existed without ever saying *for
 * whom*. These rows are what the population-context panel needs in order to
 * name the Indian cohorts and the global regions that answered — and the ones
 * that did not.
 */
export interface PopulationCoverage {
  label: string;
  source: string;
  scope: "indian" | "diaspora" | "global" | "continental";
  /** Sampled inside India, as opposed to a South Asian diaspora cohort. */
  sampled_in_india: boolean;
  /** 0–1. Null when the population was named but reported no frequency. */
  frequency: number | null;
  sample_size: number | null;
  status: ProviderStatus;
  note: string | null;
}

export interface CoverageComparison {
  indian_data_available: boolean;
  global_data_available: boolean;
  comparable: boolean;
  /** India-sampled cohorts behind the Indian column. */
  indian_populations: PopulationCoverage[];
  /** Global, continental and diaspora groups behind the reference column. */
  global_populations: PopulationCoverage[];
  notes: string[];
}

export interface EvidenceAssessment {
  confidence: "unknown" | "low" | "moderate" | "high";
  rationale: string[];
}

export interface ComparisonResult {
  status: ProviderStatus;
  /** Plain-language reading of the comparison, or why none was possible. */
  summary: string;
  /** What the deltas' non-Indian column holds ("Global", "European"). */
  reference_label: string;
  allele_frequency_deltas: AlleleFrequencyDelta[];
  coverage: CoverageComparison;
  evidence_assessment: EvidenceAssessment;
}

/** A research-interpretation statement produced by the comparison layer. */
export interface EvidenceItem {
  kind: "observation" | "caveat" | "research_direction";
  statement: string;
  derived_from: string[];
}

export interface LiteratureItem {
  id: string;
  source: string;
  title: string;
  authors: string[];
  journal: string | null;
  year: number | null;
  url: string | null;
  population_context: string | null;
  summary: string | null;
}

export interface LiteratureResult {
  provider_id: string;
  status: ProviderStatus;
  message: string | null;
  query: string;
  items: LiteratureItem[];
}

export interface ProvenanceSource {
  provider_id: string;
  label: string;
  kind: "indian_population" | "global_reference" | "literature" | "annotation";
  dataset_version: string | null;
  accessed_at: string | null;
  url: string | null;
  configured: boolean;
}

export interface Provenance {
  generated_at: string;
  sources: ProvenanceSource[];
}

export interface Limitation {
  code: string;
  message: string;
}

export interface AnalyzeResponse {
  query: AnalyzeRequest;
  identity: GenomicIdentity;
  indian_population_data: PopulationEvidence[];
  global_population_data: PopulationEvidence[];
  comparison: ComparisonResult;
  allele_profile: AlleleProfile | null;
  evidence: EvidenceItem[];
  literature: LiteratureResult;
  provenance: Provenance;
  limitations: Limitation[];
}

export interface LiteratureSearchRequest {
  query: string;
  population_context?: string | null;
  limit?: number;
}

/** GET /api/health — live reachability of every upstream source. */
export interface HealthResponse {
  checks: HealthCheck[];
  all_up: boolean;
  india_sources_up: boolean;
  note: string | null;
  warning: string | null;
  safety: string;
}

export interface HealthCheck {
  /** Stable source key (genomeindia, indigen, 1000genomes, gnomad, pubmed, ...). */
  key: string;
  /** Display label; may carry the failure reason appended to it. */
  source: string;
  up: boolean;
}
