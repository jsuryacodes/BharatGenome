"""Where providers are wired in.

Add a new provider here and it appears in /api/health, in every analysis, and
in the provenance block — no other file changes.
"""

from __future__ import annotations

from app.providers.base import (
    FuturePopulationProvider,
    GlobalReferenceProvider,
    IndianPopulationProvider,
)
from app.providers.population import GlobalAggregateProvider, IndianCohortProvider

INDIAN_PROVIDERS: list[IndianPopulationProvider] = [IndianCohortProvider()]
GLOBAL_PROVIDERS: list[GlobalReferenceProvider] = [GlobalAggregateProvider()]
#: Regional / diaspora / cohort-specific providers land here.
FUTURE_PROVIDERS: list[FuturePopulationProvider] = []


def all_genomic_providers() -> list[
    IndianPopulationProvider | GlobalReferenceProvider | FuturePopulationProvider
]:
    return [*INDIAN_PROVIDERS, *GLOBAL_PROVIDERS, *FUTURE_PROVIDERS]
