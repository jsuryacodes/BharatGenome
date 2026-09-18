"""Literature provider contract.

    LiteratureProvider
    └── PubMedProvider

Workflow this exists to serve:

    gene / variant -> literature search -> relevant papers
                   -> population context -> evidence summary

A provider returns only records a real source gave it. It never invents a
title, author, PMID, year, or conclusion.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar

from app.schemas import LiteratureResult, ProvenanceSource, ProviderHealth


class LiteratureProvider(ABC):
    provider_id: ClassVar[str]
    label: ClassVar[str]
    url: ClassVar[str | None] = None

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def configuration_hint(self) -> str: ...

    @abstractmethod
    async def search(
        self, query: str, population_context: str | None, limit: int
    ) -> LiteratureResult:
        """Papers relevant to a gene/variant, optionally population-filtered."""

    def health(self) -> ProviderHealth:
        return ProviderHealth(
            provider_id=self.provider_id,
            label=self.label,
            kind="literature",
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
            kind="literature",
            url=self.url,
            configured=self.is_configured(),
        )
