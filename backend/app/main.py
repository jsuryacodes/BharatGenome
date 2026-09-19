"""Teachsurge Backend - BharatGenome representation & transferability service.

PS-H03 | "Built on Someone Else's Genome" | KALACHAKRA 2K26

Run:  python -m uvicorn app.main:app --reload --port 8000
Docs: http://127.0.0.1:8000/docs
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response

from app.api.analyze import router as analyze_router
from app.api.routes import router
from app.config import SAFETY_NOTE

STATIC_DIR = Path(__file__).parent / "static"

DESCRIPTION = f"""
Population-aware lookup for variants, genes and regions: cross-references
**global** reference panels (1000 Genomes via the Ensembl REST API, with
gnomAD v4 as a secondary cross-reference) against **India-sampled** resources
(CSIR IndiGen and the CSIR IndiGen mobile-element callset), reports a
representation / transferability
assessment, surfaces relevant open-access literature from PubMed, and assembles
the whole thing into a citable research report.

**Query normalisation.** Any notation is accepted -- rsID, HGVS, SPDI, VCF
string, gene symbol or alias, or a region. It is resolved once at the boundary
via the Ensembl Variant Recoder and MyGene.info, so each source is queried with
an identifier it actually accepts. Every rewrite is recorded in the response.

**Scientific contract.** Every source returns one of four states:
`ok`, `absent`, `unavailable`, `n/a`. Only `ok` and `absent` are evidence.
A source that is down is never reported as "variant not present in India".

{SAFETY_NOTE}
"""

app = FastAPI(
    title="Teachsurge Backend - BharatGenome",
    description=DESCRIPTION,
    version="1.0.0",
    contact={"name": "PS-H03 prototype"},
)

# The frontend runs on a different port in development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000",
                   "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")
# The web frontend's contract (src/lib/types.ts), translated from the same lookup.
app.include_router(analyze_router, prefix="/api")


_INDEX = {
    "service": "Teachsurge Backend - BharatGenome (PS-H03)",
    "ui": "/",
    "docs": "/docs",
    "endpoints": [
        "/api/lookup?q=rs1799853",
        "POST /api/analyze {\"query\": \"MTHFR\"}",
        "/api/normalize?q=NM_000769.4:c.430C>T",
        "/api/report?q=rs1799853&format=markdown",
        "/api/frequencies?q=rs1799853",
        "/api/literature?q=CYP2C9",
        "/api/region?q=chr10:94938000-94942500",
        "/api/health",
        "/api/cohorts",
        "/api/llm",
    ],
    "safety": SAFETY_NOTE,
}


@app.get("/", include_in_schema=False)
def ui() -> Response:
    """The search UI. Falls back to the JSON index if the page is missing, so a
    deleted static file degrades into a working API rather than a 500."""
    page = STATIC_DIR / "index.html"
    if page.exists():
        return FileResponse(page, media_type="text/html")
    return JSONResponse(_INDEX)


@app.get("/api", tags=["meta"])
def api_index() -> dict[str, Any]:
    """Machine-readable index of the API."""
    return _INDEX
