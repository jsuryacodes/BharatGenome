"""Response models. Kept deliberately permissive on the nested payloads so an
upstream schema change degrades into extra fields rather than a 500."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class FrequencyRow(BaseModel):
    source: str
    population: str
    label: str
    allele: str | None = None
    af: float | None = None
    ac: int | None = None
    an: int | None = None
    scope: str
    sampled_in_india: bool = False


class Assessment(BaseModel):
    query: str
    query_type: str
    label: str
    label_text: str
    score: float | None = None
    score_meaning: str
    frequencies_compared: dict[str, Any]
    india_log2_fold_change_vs_european: float | None = None
    diaspora_proxy_relative_error: float | None = None
    allele_direction_ambiguous: bool = False
    india_sources_used: list[str] = Field(default_factory=list)
    proxy_sources_used: list[str] = Field(default_factory=list)
    signals: list[dict[str, Any]] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    method: str
    cohort_basis: str | None = None
    gene_scan_note: str | None = None


class Coverage(BaseModel):
    verdict: str
    india_queried: bool
    india_sources_ok: list[str] = Field(default_factory=list)
    india_sources_absent: list[str] = Field(default_factory=list)
    india_sources_failed: list[str] = Field(default_factory=list)
    global_sources_ok: list[str] = Field(default_factory=list)
    global_sources_absent: list[str] = Field(default_factory=list)
    sources_failed: list[str] = Field(default_factory=list)
    sources_not_applicable: list[str] = Field(default_factory=list)
    status_detail: dict[str, str] = Field(default_factory=dict)
    failure_notice: str | None = None


class NormalizedQuery(BaseModel):
    """What the raw query resolved to, and every rewrite that got it there."""

    raw: str
    kind: str
    canonical: str
    status: str = "ok"
    rsid: str | None = None
    gene_symbol: str | None = None
    gene_aliases: list[str] = Field(default_factory=list)
    gene: dict[str, Any] | None = None
    chrom: str | None = None
    pos: int | None = None
    start: int | None = None
    end: int | None = None
    ref: str | None = None
    alt: str | None = None
    hgvs_genomic: list[str] = Field(default_factory=list)
    hgvs_coding: list[str] = Field(default_factory=list)
    hgvs_protein: list[str] = Field(default_factory=list)
    spdi: list[str] = Field(default_factory=list)
    vcf_string: str | None = None
    other_ids: list[str] = Field(default_factory=list)
    alternate_alleles: list[dict[str, Any]] = Field(default_factory=list)
    region: str | None = None
    assembly: str = "GRCh38"
    literature_terms: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class Paper(BaseModel):
    pmid: str
    title: str
    abstract: str | None = None
    journal: str | None = None
    year: str | None = None
    authors: list[str] = Field(default_factory=list)
    doi: str | None = None
    pmc_id: str | None = None
    open_access: bool = False
    #: True only when PMC actually served the body. An open-access paper whose
    #: full text is embargoed has `open_access=True` and this False, and the
    #: two say different things about what was read.
    fulltext_available: bool | None = None
    fulltext: dict[str, Any] | None = None
    publication_types: list[str] = Field(default_factory=list)
    mesh_terms: list[str] = Field(default_factory=list)
    url: str
    pmc_url: str | None = None
    tier: str | None = None
    india_relevant: bool = False
    transferability_relevant: bool = False
    relevance_score: int | None = None


class Literature(BaseModel):
    source: str
    status: str
    query: str
    expanded_terms: list[str] = Field(default_factory=list)
    tiers_searched: list[str] = Field(default_factory=list)
    papers: list[Paper] = Field(default_factory=list)
    n_india_relevant: int | None = None
    n_open_access: int | None = None
    n_fulltext_retrieved: int | None = None
    n_candidates_considered: int | None = None
    reason: str | None = None


class GeneScan(BaseModel):
    gene: str | None = None
    n_variants_in_catalogue: int
    n_with_india_frequency: int
    n_comparable_to_european: int
    n_india_enriched: int
    top_divergent: list[dict[str, Any]] = Field(default_factory=list)
    india_enriched: list[dict[str, Any]] = Field(default_factory=list)
    protein_altering_divergent: list[dict[str, Any]] = Field(default_factory=list)
    thresholds: dict[str, Any] = Field(default_factory=dict)
    caveat: str


class LookupResponse(BaseModel):
    query: str
    query_type: str
    normalized: NormalizedQuery | None = None
    timestamp: str
    assembly: str
    safety: str
    gene_symbol: str | None = None
    position: dict[str, Any] | None = None
    sources: dict[str, Any]
    frequencies: list[FrequencyRow] = Field(default_factory=list)
    coverage: Coverage
    assessment: Assessment
    # Present for gene and region queries only, where a pooled score would be
    # meaningless. Undeclared fields are silently dropped by the response model,
    # so anything the UI needs has to appear here.
    gene_scan: GeneScan | None = None
    literature: Literature | None = None
    elapsed_seconds: float


class HealthCheck(BaseModel):
    #: Stable source key, matching `sources`, `coverage` and COHORTS. Clients
    #: join on this; `source` is a display label and may carry a failure reason.
    key: str
    source: str
    up: bool


class HealthResponse(BaseModel):
    checks: list[HealthCheck]
    all_up: bool
    india_sources_up: bool
    note: str | None = None
    warning: str | None = None
    safety: str
