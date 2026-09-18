"""Genomic provider contract.

    GenomicProvider
    ├── IndianPopulationProvider     (population_scope="indian")
    ├── GlobalReferenceProvider      (population_scope="global")
    └── FuturePopulationProvider     (population_scope="other")

A provider is the only thing in BharatGenome allowed to produce a genomic
number. It answers two questions about one query:

    resolve_identity()   what is this gene / variant / rsID, concretely?
    fetch_frequencies()  how common is each allele in my population?

Everything downstream — the comparison engine, the API, the UI — consumes only
these return types, so a teammate can implement a real provider without
touching any other layer.

A provider that is not configured MUST return `status="not_configured"` with a
message saying what is missing. It must never invent a frequency.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar

from app.schemas import (
    GenomicIdentity,
    PopulationEvidence,
    PopulationScope,
    ProvenanceSource,
    ProviderHealth,
    ResolvedQueryKind,
    SourceKind,
)


class GenomicProvider(ABC):
    provider_id: ClassVar[str]
    label: ClassVar[str]
    population_label: ClassVar[str]
    population_scope: ClassVar[PopulationScope]
    source_kind: ClassVar[SourceKind]
    #: Query kinds this provider can answer at all.
    supported_kinds: ClassVar[tuple[ResolvedQueryKind, ...]] = (
        "gene",
        "variant",
        "rsid",
    )
    dataset_version: ClassVar[str | None] = None
    url: ClassVar[str | None] = None

    @abstractmethod
    def is_configured(self) -> bool:
        """True once credentials / endpoints for real data are present."""

    @abstractmethod
    def configuration_hint(self) -> str:
        """One line telling an operator what to set to turn this provider on."""

    @abstractmethod
    async def resolve_identity(
        self, query: str, kind: ResolvedQueryKind
    ) -> GenomicIdentity:
        """Resolve a raw query into coordinates, alleles and identifiers."""

    @abstractmethod
    async def fetch_frequencies(self, identity: GenomicIdentity) -> PopulationEvidence:
        """Allele frequencies for this provider's population."""

    # -- shared plumbing -------------------------------------------------

    def health(self) -> ProviderHealth:
        return ProviderHealth(
            provider_id=self.provider_id,
            label=self.label,
            kind=self.source_kind,
            configured=self.is_configured(),
            detail=(
                "Provider is configured."
                if self.is_configured()
                else self.configuration_hint()
            ),
        )

    def provenance(self) -> ProvenanceSource:
        return ProvenanceSource(
            provider_id=self.provider_id,
            label=self.label,
            kind=self.source_kind,
            dataset_version=self.dataset_version,
            url=self.url,
            configured=self.is_configured(),
        )

    def _unconfigured_evidence(self) -> PopulationEvidence:
        return PopulationEvidence(
            provider_id=self.provider_id,
            provider_label=self.label,
            population_label=self.population_label,
            population_scope=self.population_scope,
            dataset_version=self.dataset_version,
            status="not_configured",
            message=self.configuration_hint(),
        )


class IndianPopulationProvider(GenomicProvider, ABC):
    """Evidence from Indian population cohorts."""

    population_scope: ClassVar[PopulationScope] = "indian"
    source_kind: ClassVar[SourceKind] = "indian_population"


class GlobalReferenceProvider(GenomicProvider, ABC):
    """Evidence from broad global / reference aggregations."""

    population_scope: ClassVar[PopulationScope] = "global"
    source_kind: ClassVar[SourceKind] = "global_reference"


class FuturePopulationProvider(GenomicProvider, ABC):
    """Any other cohort added later (regional, diaspora, disease-specific)."""

    population_scope: ClassVar[PopulationScope] = "other"
    source_kind: ClassVar[SourceKind] = "indian_population"
