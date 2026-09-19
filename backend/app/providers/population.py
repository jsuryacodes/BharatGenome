"""Concrete population providers.

Both are thin adapters over `http_adapter`: unconfigured by default, and backed
by a real service the moment its endpoint env var is set. No genomic dataset is
bundled in this repository and no frequency is ever fabricated.

Intended real backends (each to be stood up behind its own endpoint by the
genomic-data teammate, honouring each source's licence and access terms):

  * Indian scope  — GenomeIndia / IndiGen-derived aggregate frequencies.
  * Global scope  — gnomAD or an equivalent broad reference aggregation.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar

import httpx

from app.config import get_settings
from app.providers.base import (
    GenomicProvider,
    GlobalReferenceProvider,
    IndianPopulationProvider,
)
from app.providers.http_adapter import get_json
from app.schemas import (
    AlleleFrequency,
    GenomicIdentity,
    PopulationEvidence,
    ResolvedQueryKind,
)


class _HttpPopulationProvider(GenomicProvider, ABC):
    """Shared request/parse logic for the two scoped providers below."""

    endpoint_env: ClassVar[str]

    @abstractmethod
    def _endpoint(self) -> str | None:
        """Base URL of the backing service, or None when unset."""

    @abstractmethod
    def _api_key(self) -> str | None:
        """Bearer token for the backing service, if it needs one."""

    def is_configured(self) -> bool:
        return self._endpoint() is not None

    def configuration_hint(self) -> str:
        return (
            f"Set {self.endpoint_env} to a service implementing the "
            "BharatGenome provider contract (docs/data-providers.md)."
        )

    async def resolve_identity(
        self, query: str, kind: ResolvedQueryKind
    ) -> GenomicIdentity:
        endpoint = self._endpoint()
        if endpoint is None:
            return GenomicIdentity(
                resolved_query=query,
                kind=kind,
                rsid=query if kind == "rsid" else None,
                gene_symbol=query.upper() if kind == "gene" else None,
                status="not_configured",
                message=self.configuration_hint(),
            )
        try:
            payload = await get_json(
                endpoint, "identity", {"query": query, "kind": kind}, self._api_key()
            )
        except (httpx.HTTPError, ValueError) as exc:
            return GenomicIdentity(
                resolved_query=query,
                kind=kind,
                status="error",
                message=f"{self.label} identity lookup failed: {exc}",
            )
        payload.setdefault("resolved_query", query)
        payload.setdefault("kind", kind)
        payload.setdefault("status", "ok")
        return GenomicIdentity.model_validate(payload)

    async def fetch_frequencies(self, identity: GenomicIdentity) -> PopulationEvidence:
        endpoint = self._endpoint()
        if endpoint is None:
            return self._unconfigured_evidence()

        if identity.kind not in self.supported_kinds:
            return PopulationEvidence(
                provider_id=self.provider_id,
                provider_label=self.label,
                population_label=self.population_label,
                population_scope=self.population_scope,
                status="unsupported_query",
                message=f"{self.label} does not answer {identity.kind} queries.",
            )

        try:
            payload = await get_json(
                endpoint,
                "frequencies",
                {"query": identity.resolved_query, "kind": identity.kind},
                self._api_key(),
            )
        except (httpx.HTTPError, ValueError) as exc:
            return PopulationEvidence(
                provider_id=self.provider_id,
                provider_label=self.label,
                population_label=self.population_label,
                population_scope=self.population_scope,
                status="error",
                message=f"{self.label} frequency lookup failed: {exc}",
            )

        frequencies = [
            AlleleFrequency.model_validate(item)
            for item in payload.get("frequencies", [])
        ]
        return PopulationEvidence(
            provider_id=self.provider_id,
            provider_label=self.label,
            population_label=payload.get("population_label") or self.population_label,
            population_scope=self.population_scope,
            dataset_version=payload.get("dataset_version") or self.dataset_version,
            sample_size=payload.get("sample_size"),
            frequencies=frequencies,
            status="ok" if frequencies else "no_data",
            message=(
                None
                if frequencies
                else f"{self.label} has no frequency record for this query."
            ),
        )


class IndianCohortProvider(_HttpPopulationProvider, IndianPopulationProvider):
    provider_id: ClassVar[str] = "indian-cohort"
    label: ClassVar[str] = "Indian population cohort service"
    population_label: ClassVar[str] = "Indian population (aggregate)"
    endpoint_env: ClassVar[str] = "INDIAN_PROVIDER_ENDPOINT"

    def _endpoint(self) -> str | None:
        return get_settings().indian_provider_endpoint

    def _api_key(self) -> str | None:
        return get_settings().indian_provider_api_key


class GlobalAggregateProvider(_HttpPopulationProvider, GlobalReferenceProvider):
    provider_id: ClassVar[str] = "global-aggregate"
    label: ClassVar[str] = "Global reference aggregation service"
    population_label: ClassVar[str] = "Global reference population"
    endpoint_env: ClassVar[str] = "GLOBAL_PROVIDER_ENDPOINT"

    def _endpoint(self) -> str | None:
        return get_settings().global_provider_endpoint

    def _api_key(self) -> str | None:
        return get_settings().global_provider_api_key
