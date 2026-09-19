"""HTTP API. Thin: every route delegates to app.service or app.report."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse

from app import normalize as normalize_mod
from app import service
from app.config import COHORTS, SAFETY_NOTE
from app.core import cache
from app.llm import client as llm_client
from app.report import builder as report_builder
from app.report import render as report_render
from app.schemas import HealthResponse, LookupResponse
from app.sources import csir, pubmed

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["meta"])
def health() -> dict[str, Any]:
    """Which upstream sources are reachable right now. Run this before a demo."""
    return service.health()


@router.get("/cohorts", tags=["meta"])
def cohorts() -> dict[str, Any]:
    """Provenance and sampling caveats for every resource this tool reads."""
    return {"cohorts": COHORTS, "csir_callset": csir.summary(),
            "safety": SAFETY_NOTE}


@router.get("/llm", tags=["meta"])
def llm_status() -> dict[str, Any]:
    """Whether a narrative can be generated, and by which model.

    Checked without spending a request, so an operator can tell a missing key
    from a broken one before running a report.
    """
    return {"llm": llm_client.availability(), "safety": SAFETY_NOTE}


@router.get("/normalize", tags=["query"])
def normalize(
    q: str = Query(..., min_length=1, max_length=200,
                   description="rsID, HGVS, SPDI, VCF string, gene symbol, "
                               "alias, or region"),
) -> dict[str, Any]:
    """What a query resolves to, and why -- without running the full lookup.

    Useful on its own: it is the fastest way to check that an unusual notation
    is understood before spending a minute on the databases behind it.
    """
    return {"normalized": normalize_mod.normalize(q).as_dict(),
            "safety": SAFETY_NOTE}


@router.get("/lookup", response_model=LookupResponse, tags=["query"])
def lookup(
    q: str = Query(..., min_length=2, max_length=200,
                   description="rsID (rs1799853), HGVS (NM_000769.4:c.430C>T), "
                               "VCF string (10-94942290-C-T), gene symbol or "
                               "alias (CYP2C9, CYPIIC9), or region "
                               "(chr10:94938000-94942500)"),
    literature: bool = Query(True, description="also run the PubMed retrieval step"),
    max_papers: int = Query(8, ge=1, le=25),
) -> dict[str, Any]:
    """The full PS-H03 workflow: normalise, cross-reference, assess, retrieve."""
    try:
        return service.lookup(q, literature=literature, max_papers=max_papers)
    except Exception as exc:  # a source bug must not take the API down
        raise HTTPException(
            status_code=500, detail=f"{type(exc).__name__}: {exc}") from exc


@router.get("/frequencies", tags=["query"])
def frequencies(q: str = Query(..., min_length=2, max_length=200)) -> dict[str, Any]:
    """Just the normalised frequency table - the input to any plot."""
    result = service.lookup(q, literature=False)
    return {
        "query": result["query"],
        "normalized": result["normalized"],
        "frequencies": result["frequencies"],
        "compared": result["assessment"]["frequencies_compared"],
        "safety": SAFETY_NOTE,
    }


@router.get("/literature", tags=["query"])
def literature(
    q: str = Query(..., min_length=2, max_length=200),
    gene: str | None = Query(None),
    max_papers: int = Query(8, ge=1, le=25),
    fulltext: bool = Query(True, description="fetch open-access full text from PMC"),
) -> dict[str, Any]:
    """Literature retrieval on its own, for the research-assistant component.

    The query is normalised first so aliases and HGVS widen the search the same
    way they do in a full lookup.
    """
    nq = normalize_mod.normalize(q)
    return pubmed.search(nq.canonical, gene=gene or nq.gene_symbol,
                         max_results=max_papers, terms=nq.literature_terms,
                         fulltext=fulltext)


@router.get("/region", tags=["query"])
def region(
    q: str = Query(..., description="chrN:start-end in GRCh38"),
) -> dict[str, Any]:
    """The India-sampled mobile-element callset across a genomic window.

    The IndiGen browser API and the Ensembl variation endpoint are both keyed
    on an identifier rather than a range, so a window is answered by the one
    India-sampled resource this service can scan positionally: the CSIR Alu
    callset. For allele frequencies, query a gene symbol or an rsID.
    """
    nq = normalize_mod.normalize(q)
    return csir.by_region(nq.chrom, nq.start, nq.end).as_dict()


@router.get("/report", tags=["report"], response_model=None)
def report(
    q: str = Query(..., min_length=2, max_length=200,
                   description="the same inputs /lookup accepts"),
    format: str = Query("json", pattern="^(json|markdown|md)$"),
    narrative: bool = Query(True, description="generate the LLM-written sections"),
    literature: bool = Query(True),
    max_papers: int = Query(8, ge=1, le=25),
) -> dict[str, Any] | PlainTextResponse:
    """A full research report: comparison, literature survey, methods, limits.

    `format=markdown` returns the document itself; `format=json` returns the
    same report as structured data, which is what a frontend should render.

    With `narrative=false`, or with no LLM configured, every measured result is
    still produced and the prose sections carry the reason they are missing.
    """
    try:
        built = report_builder.build(q, max_papers=max_papers,
                                     narrative=narrative, literature=literature)
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"{type(exc).__name__}: {exc}") from exc

    if format in ("markdown", "md"):
        return PlainTextResponse(report_render.to_markdown(built),
                                 media_type="text/markdown; charset=utf-8")
    return built


@router.post("/cache/clear", tags=["meta"])
def clear_cache() -> dict[str, Any]:
    return {"cleared_files": cache.clear()}
