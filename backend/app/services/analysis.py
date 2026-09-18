"""Orchestration for POST /api/analyze.

Resolve identity -> fan out to population providers -> compare -> interpret ->
attach literature, provenance and limitations. The API layer holds no logic, so
adding a provider never means editing a route.
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence

from app.comparison.engine import build_evidence, run_comparison
from app.literature.pubmed import LITERATURE_PROVIDER
from app.providers.base import GenomicProvider
from app.providers.query import detect_query_kind
from app.providers.registry import (
    GLOBAL_PROVIDERS,
    INDIAN_PROVIDERS,
    all_genomic_providers,
)
from app.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    GenomicIdentity,
    Limitation,
    PopulationEvidence,
    Provenance,
    ResolvedQueryKind,
)

PROTOTYPE_LIMITATIONS = [
    Limitation(
        code="research_prototype",
        message=(
            "BharatGenome is a research and educational prototype. It does not "
            "provide diagnosis, treatment advice, disease prediction, or "
            "clinical decision support."
        ),
    ),
    Limitation(
        code="aggregate_only",
        message=(
            "All figures are population aggregates. They describe groups, not "
            "individuals, and no individual-level genetic data is stored."
        ),
    ),
]


async def _resolve_identity(query: str, kind: ResolvedQueryKind) -> GenomicIdentity:
    """First provider that can resolve wins; otherwise report why none could."""
    for provider in [*INDIAN_PROVIDERS, *GLOBAL_PROVIDERS]:
        identity = await provider.resolve_identity(query, kind)
        if identity.status == "ok":
            return identity
    return GenomicIdentity(
        resolved_query=query,
        kind=kind,
        gene_symbol=query.upper() if kind == "gene" else None,
        rsid=query if kind == "rsid" else None,
        status="not_configured",
        message=(
            "No configured provider could resolve this query to genomic "
            "coordinates yet."
        ),
    )


async def analyze(request: AnalyzeRequest) -> AnalyzeResponse:
    kind = detect_query_kind(request.query, request.kind)
    identity = await _resolve_identity(request.query, kind)

    indian, global_ = await asyncio.gather(
        _gather(INDIAN_PROVIDERS, identity),
        _gather(GLOBAL_PROVIDERS, identity),
    )

    comparison = run_comparison(indian, global_)
    evidence = build_evidence(identity, comparison)
    literature = await LITERATURE_PROVIDER.search(
        query=identity.gene_symbol or identity.resolved_query,
        population_context="Indian population",
        limit=10,
    )

    limitations = [*PROTOTYPE_LIMITATIONS]
    unconfigured = [
        p.label for p in all_genomic_providers() if not p.is_configured()
    ]
    if unconfigured:
        limitations.append(
            Limitation(
                code="providers_not_configured",
                message=(
                    "No live genomic provider is configured yet for: "
                    + ", ".join(unconfigured)
                    + ". BharatGenome reports this rather than estimating values."
                ),
            )
        )
    if not LITERATURE_PROVIDER.is_configured():
        limitations.append(
            Limitation(
                code="literature_not_configured",
                message=(
                    "No literature provider is configured yet, so no papers are "
                    "listed. Nothing is inferred in their absence."
                ),
            )
        )

    return AnalyzeResponse(
        query=request,
        identity=identity,
        indian_population_data=indian,
        global_population_data=global_,
        comparison=comparison,
        evidence=evidence,
        literature=literature,
        provenance=Provenance(
            sources=[
                *(p.provenance() for p in all_genomic_providers()),
                LITERATURE_PROVIDER.provenance(),
            ]
        ),
        limitations=limitations,
    )


async def _gather(
    providers: Sequence[GenomicProvider], identity: GenomicIdentity
) -> list[PopulationEvidence]:
    return list(
        await asyncio.gather(*(p.fetch_frequencies(identity) for p in providers))
    )
