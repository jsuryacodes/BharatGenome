"""BharatGenome API contract.

Mirrors `src/lib/types.ts` one-for-one. Change both together — these schemas
are what every genomic and literature provider implementation must produce.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

QueryKind = Literal["gene", "variant", "rsid", "auto"]
ResolvedQueryKind = Literal["gene", "variant", "rsid"]
PopulationScope = Literal["indian", "global", "other"]
SourceKind = Literal["indian_population", "global_reference", "literature", "annotation"]

#: Why a provider returned nothing, so the UI never has to guess.
ProviderStatus = Literal[
    "ok", "not_configured", "no_data", "unsupported_query", "error"
]


class AnalyzeRequest(BaseModel):
    query: str = Field(min_length=1, max_length=120)
    kind: QueryKind = "auto"

    @field_validator("query")
    @classmethod
    def _strip(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("query must not be blank")
        return stripped


class GenomicIdentity(BaseModel):
    resolved_query: str
    kind: ResolvedQueryKind
    gene_symbol: str | None = None
    rsid: str | None = None
    chromosome: str | None = None
    position: int | None = None
    reference_allele: str | None = None
    alternate_alleles: list[str] = Field(default_factory=list)
    assembly: str | None = None
    status: ProviderStatus = "not_configured"
    message: str | None = None


class AlleleFrequency(BaseModel):
    allele: str
    #: 0-1. None when the provider knows the allele but not its frequency.
    frequency: float | None = None
    allele_count: int | None = None
    allele_number: int | None = None


class PopulationEvidence(BaseModel):
    """One population's view of the query, from exactly one provider."""

    provider_id: str
    provider_label: str
    population_label: str
    population_scope: PopulationScope
    dataset_version: str | None = None
    sample_size: int | None = None
    frequencies: list[AlleleFrequency] = Field(default_factory=list)
    status: ProviderStatus = "not_configured"
    message: str | None = None


class AlleleFrequencyDelta(BaseModel):
    allele: str
    indian_frequency: float | None = None
    global_frequency: float | None = None
    absolute_difference: float | None = None
    fold_change: float | None = None
    direction: Literal[
        "higher_in_indian", "higher_in_global", "similar", "unknown"
    ] = "unknown"


class CoverageComparison(BaseModel):
    indian_data_available: bool = False
    global_data_available: bool = False
    comparable: bool = False
    notes: list[str] = Field(default_factory=list)


class EvidenceAssessment(BaseModel):
    confidence: Literal["unknown", "low", "moderate", "high"] = "unknown"
    rationale: list[str] = Field(default_factory=list)


class ComparisonResult(BaseModel):
    status: ProviderStatus = "not_configured"
    #: Plain-language reading of the comparison, or why none was possible.
    summary: str
    allele_frequency_deltas: list[AlleleFrequencyDelta] = Field(default_factory=list)
    coverage: CoverageComparison = Field(default_factory=CoverageComparison)
    evidence_assessment: EvidenceAssessment = Field(default_factory=EvidenceAssessment)


class EvidenceItem(BaseModel):
    """A research-interpretation statement produced by the comparison layer."""

    kind: Literal["observation", "caveat", "research_direction"]
    statement: str
    derived_from: list[str] = Field(default_factory=list)


class LiteratureItem(BaseModel):
    id: str
    source: str
    title: str
    authors: list[str] = Field(default_factory=list)
    journal: str | None = None
    year: int | None = None
    url: str | None = None
    population_context: str | None = None
    summary: str | None = None


class LiteratureResult(BaseModel):
    provider_id: str
    status: ProviderStatus = "not_configured"
    message: str | None = None
    query: str
    items: list[LiteratureItem] = Field(default_factory=list)


class LiteratureSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    population_context: str | None = None
    limit: int = Field(default=10, ge=1, le=50)


class ProvenanceSource(BaseModel):
    provider_id: str
    label: str
    kind: SourceKind
    dataset_version: str | None = None
    accessed_at: datetime | None = None
    url: str | None = None
    configured: bool = False


class Provenance(BaseModel):
    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(tz=UTC)
    )
    sources: list[ProvenanceSource] = Field(default_factory=list)


class Limitation(BaseModel):
    code: str
    message: str


class AnalyzeResponse(BaseModel):
    query: AnalyzeRequest
    identity: GenomicIdentity
    indian_population_data: list[PopulationEvidence] = Field(default_factory=list)
    global_population_data: list[PopulationEvidence] = Field(default_factory=list)
    comparison: ComparisonResult
    evidence: list[EvidenceItem] = Field(default_factory=list)
    literature: LiteratureResult
    provenance: Provenance = Field(default_factory=Provenance)
    limitations: list[Limitation] = Field(default_factory=list)


class ProviderHealth(BaseModel):
    provider_id: str
    label: str
    kind: SourceKind
    configured: bool
    detail: str


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    version: str
    providers: list[ProviderHealth] = Field(default_factory=list)
