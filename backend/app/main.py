"""BharatGenome API."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import VERSION, get_settings
from app.literature.pubmed import LITERATURE_PROVIDER
from app.providers.registry import all_genomic_providers
from app.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    HealthResponse,
    LiteratureResult,
    LiteratureSearchRequest,
)
from app.services.analysis import analyze

app = FastAPI(
    title="BharatGenome API",
    version=VERSION,
    description=(
        "Compares Indian and global genomic evidence. Returns an explicit "
        "'not configured' state rather than invented genomic results."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(get_settings().allowed_origins),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(
        version=VERSION,
        providers=[
            *(p.health() for p in all_genomic_providers()),
            LITERATURE_PROVIDER.health(),
        ],
    )


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_endpoint(request: AnalyzeRequest) -> AnalyzeResponse:
    return await analyze(request)


@app.post("/api/literature/search", response_model=LiteratureResult)
async def literature_search(request: LiteratureSearchRequest) -> LiteratureResult:
    return await LITERATURE_PROVIDER.search(
        query=request.query,
        population_context=request.population_context,
        limit=request.limit,
    )
