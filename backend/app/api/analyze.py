"""POST /api/analyze -- the contract the Next.js Explore page renders.

The frontend (src/lib/types.ts) was built against an `AnalyzeResponse` shape:
identity, Indian and global population evidence, a comparison, evidence items,
literature, provenance and limitations. The pipeline in app.service answers the
same question with richer, source-keyed data. This module is only a translation
between the two: it runs `service.lookup` and reshapes its output. Every
frequency and label is read from the lookup; the only arithmetic here is the
difference and ratio the comparison table displays. A source that could not be
queried stays visibly unknown.
"""

from __future__ import annotations

import json
import queue
import threading
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app import service
from app.config import COHORTS, SAFETY_NOTE

router = APIRouter()

QueryKind = Literal["gene", "variant", "rsid", "auto"]
ProviderStatus = Literal["ok", "not_configured", "no_data", "unsupported_query", "error"]
Direction = Literal["higher_in_indian", "higher_in_global", "similar", "unknown"]


# --- contract models (mirror src/lib/types.ts one-for-one) -------------------
class AnalyzeRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=200)
    kind: QueryKind = "auto"


class GenomicIdentity(BaseModel):
    resolved_query: str
    kind: Literal["gene", "variant", "rsid", "region"]
    gene_symbol: str | None = None
    rsid: str | None = None
    chromosome: str | None = None
    position: int | None = None
    reference_allele: str | None = None
    alternate_alleles: list[str] = Field(default_factory=list)
    assembly: str | None = None
    status: ProviderStatus
    message: str | None = None


class AlleleFrequency(BaseModel):
    allele: str
    frequency: float | None = None
    allele_count: int | None = None
    allele_number: int | None = None


class PopulationEvidence(BaseModel):
    provider_id: str
    provider_label: str
    population_label: str
    population_scope: Literal["indian", "global", "other"]
    dataset_version: str | None = None
    sample_size: int | None = None
    frequencies: list[AlleleFrequency] = Field(default_factory=list)
    status: ProviderStatus
    message: str | None = None


class AlleleFrequencyDelta(BaseModel):
    allele: str
    indian_frequency: float | None = None
    global_frequency: float | None = None
    absolute_difference: float | None = None
    fold_change: float | None = None
    direction: Direction


class CoverageComparison(BaseModel):
    indian_data_available: bool
    global_data_available: bool
    comparable: bool
    notes: list[str] = Field(default_factory=list)


class EvidenceAssessment(BaseModel):
    confidence: Literal["unknown", "low", "moderate", "high"]
    rationale: list[str] = Field(default_factory=list)


class ComparisonResult(BaseModel):
    status: ProviderStatus
    summary: str
    allele_frequency_deltas: list[AlleleFrequencyDelta] = Field(default_factory=list)
    coverage: CoverageComparison
    evidence_assessment: EvidenceAssessment


class EvidenceItem(BaseModel):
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
    status: ProviderStatus
    message: str | None = None
    query: str
    items: list[LiteratureItem] = Field(default_factory=list)


class ProvenanceSource(BaseModel):
    provider_id: str
    label: str
    kind: Literal["indian_population", "global_reference", "literature", "annotation"]
    dataset_version: str | None = None
    accessed_at: str | None = None
    url: str | None = None
    configured: bool


class Provenance(BaseModel):
    generated_at: str
    sources: list[ProvenanceSource]


class Limitation(BaseModel):
    code: str
    message: str


class AnalyzeResponse(BaseModel):
    query: AnalyzeRequest
    identity: GenomicIdentity
    indian_population_data: list[PopulationEvidence]
    global_population_data: list[PopulationEvidence]
    comparison: ComparisonResult
    evidence: list[EvidenceItem]
    literature: LiteratureResult
    provenance: Provenance
    limitations: list[Limitation]


# --- translation -------------------------------------------------------------
#: The four source states onto the frontend's five. `unavailable` is an error,
#: never `no_data`: a source that did not answer is not evidence of absence.
_STATUS: dict[str, ProviderStatus] = {
    "ok": "ok",
    "absent": "no_data",
    "unavailable": "error",
    "n/a": "unsupported_query",
}

_INDIA_KEYS = ("genomeindia", "indigen", "csir_alu", "indigen_vcf")
_GLOBAL_KEYS = ("1000genomes", "gnomad")

#: 1000 Genomes super-population codes, which Ensembl reports without a name.
_SUPERPOP = {
    "ALL": "All 1000 Genomes samples",
    "AFR": "African",
    "AMR": "Admixed American",
    "EAS": "East Asian",
    "EUR": "European",
    "SAS": "South Asian (diaspora proxy)",
}

_TIER_LABEL = {
    "india_specific": "India-specific search",
    "transferability": "transferability search",
    "broad": "broad search",
}

#: Rows shown in the comparison table for a gene query.
MAX_GENE_ROWS = 12


def _status(src: dict[str, Any]) -> ProviderStatus:
    return _STATUS.get(str(src.get("status")), "error")


def _label(key: str, src: dict[str, Any]) -> str:
    return str(src.get("source") or service.SOURCE_LABELS.get(key, key))


def _population_evidence(key: str, src: dict[str, Any],
                         scope: Literal["indian", "global"]) -> list[PopulationEvidence]:
    """One entry per (dataset, population) the source reported frequencies for.

    A source that returned no frequency rows still gets one entry carrying its
    status and reason, so the UI can say *why* a column is empty.
    """
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in src.get("frequencies") or []:
        groups.setdefault((row["source"], row["population"]), []).append(row)

    out: list[PopulationEvidence] = []
    for (dataset, population), rows in groups.items():
        label = rows[0].get("label") or population
        if dataset == "1000G" and label == population:
            label = _SUPERPOP.get(population, population)
        ans = [r["an"] for r in rows if r.get("an")]
        sample = max(ans) // 2 if ans else None
        if sample is None and dataset == "1000G" and population == "ALL":
            sample = COHORTS["1000genomes"]["n_genomes"]
        row_scope = rows[0].get("scope")
        out.append(PopulationEvidence(
            provider_id=key,
            provider_label=(f"{_label(key, src)} ({dataset.split('-', 1)[1]}s)"
                            if dataset.startswith("gnomAD-") else _label(key, src)),
            population_label=str(label),
            population_scope=("indian" if row_scope == "india"
                              else "other" if row_scope == "india_proxy" else "global"),
            dataset_version=dataset,
            sample_size=sample,
            frequencies=[
                AlleleFrequency(allele=str(r.get("allele") or "?"), frequency=r.get("af"),
                                allele_count=r.get("ac"), allele_number=r.get("an"))
                for r in rows
            ],
            status="ok",
            message=src.get("caveat"),
        ))

    if not out:
        cohort = COHORTS.get(key)
        out.append(PopulationEvidence(
            provider_id=key,
            provider_label=_label(key, src),
            population_label=cohort["name"] if cohort else _label(key, src),
            population_scope=scope,
            sample_size=cohort["n_genomes"] if cohort else None,
            status=_status(src),
            message=src.get("reason") or src.get("caveat"),
        ))
    return out


def _global_priority(ev: PopulationEvidence) -> int:
    """Which global row the side-by-side panel shows first: the cohort-wide
    figure, then European ancestry, then everything else."""
    if ev.status != "ok":
        return 9
    if ev.dataset_version == "1000G" and ev.population_label == _SUPERPOP["ALL"]:
        return 0
    if ev.population_label in ("Non-Finnish European", "European"):
        return 1
    if ev.population_scope == "global":
        return 2
    return 3


#: Below this absolute gap (0.2 percentage points) two frequencies read as the
#: same, whatever their ratio: 0.0001 vs 0.0003 is noise, not a 3x difference.
SIMILAR_ABS_DIFF = 0.002


def _delta(label: str, indian: float | None, other: float | None,
           fold: float | None = None, *,
           use_given_fold: bool = False) -> AlleleFrequencyDelta:
    if indian is None or other is None:
        return AlleleFrequencyDelta(allele=label, indian_frequency=indian,
                                    global_frequency=other, direction="unknown")
    diff = abs(indian - other)
    if not use_given_fold:
        fold = indian / other if other > 0 else None
    direction: Direction
    if diff < SIMILAR_ABS_DIFF or (fold is not None and 0.8 <= fold <= 1.25):
        direction = "similar"
    else:
        direction = "higher_in_indian" if indian > other else "higher_in_global"
    return AlleleFrequencyDelta(allele=label, indian_frequency=indian,
                                global_frequency=other, absolute_difference=diff,
                                fold_change=fold, direction=direction)


def _variant_deltas(assessment: dict[str, Any]) -> list[AlleleFrequencyDelta]:
    fc = assessment.get("frequencies_compared") or {}
    india = fc.get("india_sampled_maf")
    rows = [
        ("MAF · global", fc.get("global_maf")),
        ("MAF · European ancestry", fc.get("european_ancestry_maf")),
        ("MAF · South Asian diaspora", fc.get("diaspora_proxy_maf")),
    ]
    return [_delta(label, india, other) for label, other in rows
            if india is not None or other is not None]


def _gene_rows(scan: dict[str, Any]) -> list[dict[str, Any]]:
    """Protein-altering divergent variants first, then India-enriched, then the
    most divergent overall -- de-duplicated, because the lists overlap."""
    seen: set[tuple[Any, Any]] = set()
    rows: list[dict[str, Any]] = []
    for bucket in ("protein_altering_divergent", "india_enriched", "top_divergent"):
        for v in scan.get(bucket) or []:
            ident = (v.get("rsid") or v.get("pos"), v.get("alt"))
            if ident in seen:
                continue
            seen.add(ident)
            rows.append(v)
    return rows[:MAX_GENE_ROWS]


def _variant_name(v: dict[str, Any]) -> str:
    name = v.get("rsid") or f"{v.get('chrom')}:{v.get('pos')}"
    if v.get("ref") and v.get("alt"):
        name += f" {v['ref']}>{v['alt']}"
    return str(name)


def _confidence(assessment: dict[str, Any], coverage: dict[str, Any],
                is_gene: bool) -> Literal["unknown", "low", "moderate", "high"]:
    label = assessment.get("label")
    if label == "INSUFFICIENT_DATA":
        return "unknown"
    if is_gene or label in ("PROXY_ONLY", "ABSENT_FROM_INDIAN_PANELS"):
        # A catalogue scan against annotated frequencies, or one side missing.
        return "low"
    fc = assessment.get("frequencies_compared") or {}
    if (not coverage.get("india_sources_failed")
            and not assessment.get("allele_direction_ambiguous")
            and (fc.get("india_allele_number") or 0) >= 2000):
        return "high"
    return "moderate"


def _literature(lit: dict[str, Any] | None, query: str) -> LiteratureResult:
    if not lit:
        return LiteratureResult(provider_id="pubmed", status="not_configured",
                                query=query, message="Literature retrieval was not run.")
    items = []
    # India-specific hits first; the sort is stable, so each tier keeps the
    # retrieval's own relevance order.
    rank = {tier: i for i, tier in enumerate(_TIER_LABEL)}
    papers = sorted(lit.get("papers") or [],
                    key=lambda p: rank.get(str(p.get("tier")), len(rank)))
    for p in papers:
        abstract = (p.get("abstract") or "").strip()
        year = str(p.get("year") or "")
        items.append(LiteratureItem(
            id=str(p.get("pmid")),
            source="pubmed",
            title=str(p.get("title") or "Untitled"),
            authors=list(p.get("authors") or []),
            journal=p.get("journal"),
            year=int(year) if year.isdigit() else None,
            url=p.get("url"),
            population_context=_TIER_LABEL.get(str(p.get("tier")), p.get("tier")),
            summary=(abstract[:420].rsplit(" ", 1)[0] + "…") if len(abstract) > 420
            else (abstract or None),
        ))
    return LiteratureResult(provider_id="pubmed",
                            status=_STATUS.get(str(lit.get("status")), "error"),
                            message=lit.get("reason"),
                            query=str(lit.get("query") or query), items=items)


def build(request: AnalyzeRequest, result: dict[str, Any]) -> AnalyzeResponse:
    nq: dict[str, Any] = result.get("normalized") or {}
    sources: dict[str, dict[str, Any]] = result.get("sources") or {}
    coverage: dict[str, Any] = result.get("coverage") or {}
    assessment: dict[str, Any] = result.get("assessment") or {}
    scan: dict[str, Any] | None = result.get("gene_scan")
    kind = str(result.get("query_type") or nq.get("kind") or "gene")
    is_gene = kind in ("gene", "region")

    # --- identity
    gene_info = nq.get("gene") or {}
    notes = [str(n) for n in nq.get("notes") or []]
    if gene_info.get("name"):
        notes.insert(0, f"{nq.get('gene_symbol')}: {gene_info['name']}.")
    alts = [str(a["allele"]) for a in nq.get("alternate_alleles") or []
            if a.get("allele")]
    identity = GenomicIdentity(
        resolved_query=str(nq.get("canonical") or request.query),
        kind=kind if kind in ("gene", "variant", "rsid", "region") else "gene",  # type: ignore[arg-type]
        gene_symbol=result.get("gene_symbol") or nq.get("gene_symbol"),
        rsid=nq.get("rsid"),
        chromosome=nq.get("chrom"),
        position=nq.get("pos") or nq.get("start"),
        reference_allele=nq.get("ref"),
        alternate_alleles=alts or ([nq["alt"]] if nq.get("alt") else []),
        assembly=nq.get("assembly") or "GRCh38",
        # "ambiguous" resolved (to several ALTs); the message says which was used.
        status="no_data" if nq.get("status") == "unresolved" else "ok",
        message=" ".join(notes) or None,
    )

    # --- population evidence
    indian: list[PopulationEvidence] = []
    global_: list[PopulationEvidence] = []
    for key, src in sources.items():
        if key in _INDIA_KEYS:
            if is_gene and src.get("status") == "ok" and key != "csir_alu":
                # A gene has hundreds of variants, not one allele split. The
                # per-variant comparison is the table; this card summarises it.
                total = src.get("variants_total") or len(src.get("variants") or [])
                cohort = COHORTS.get(key)
                indian.append(PopulationEvidence(
                    provider_id=key, provider_label=_label(key, src),
                    population_label=cohort["name"] if cohort else _label(key, src),
                    population_scope="indian",
                    sample_size=cohort["n_genomes"] if cohort else None,
                    status="ok",
                    message=(f"{total} variants in "
                             f"{identity.gene_symbol or 'this region'} catalogued "
                             f"with an Indian allele frequency. The table below "
                             f"compares the most divergent of them variant by "
                             f"variant."),
                ))
            else:
                indian.extend(_population_evidence(key, src, "indian"))
        elif key in _GLOBAL_KEYS:
            global_.extend(_population_evidence(key, src, "global"))
    # Sources that answered go first: the side-by-side panel shows entry [0].
    indian.sort(key=lambda e: e.status != "ok")
    global_.sort(key=_global_priority)

    # --- comparison
    cov_notes = [str(coverage["verdict"])] if coverage.get("verdict") else []
    if is_gene and scan:
        rows = _gene_rows(scan)
        # The scan's own fold change: it is left empty where the European
        # frequency is too small to divide by, and a 1,500x ratio off a
        # near-zero denominator would say more about noise than about India.
        deltas = [_delta(_variant_name(v), v.get("maf_india"),
                         v.get("maf_european_annotated"),
                         v.get("fold_change_vs_european"), use_given_fold=True)
                  for v in rows]
        cov_notes.append(
            "For a gene, the Global column holds the European-ancestry frequency "
            "(gnomAD / 1000 Genomes) annotated inside each IndiGen record, not a "
            "value fetched live. Search a variant's rsID for the full live comparison.")
        summary = (f"{assessment.get('label_text', '')}. "
                   f"{scan.get('n_variants_in_catalogue', 0)} catalogued variants "
                   f"scanned; "
                   f"{scan.get('n_comparable_to_european', 0)} could be compared with "
                   f"European-ancestry data and {scan.get('n_india_enriched', 0)} are "
                   f"common in India but near-absent in Europe.")
    else:
        deltas = _variant_deltas(assessment)
        if deltas:
            cov_notes.append(
                "Differences compare minor-allele frequencies (MAF): the India-sampled "
                "value against the cohort-wide global, European-ancestry and South "
                "Asian diaspora figures.")
        score = assessment.get("score")
        summary = str(assessment.get("label_text")
                      or "No assessment could be made") + "."
        if score is not None:
            summary += (f" Transferability score {score:g}/100 (heuristic, not a "
                        f"clinical metric).")
    for key in coverage.get("sources_failed") or []:
        src = sources.get(key, {})
        cov_notes.append(f"{_label(key, src)} could not be queried"
                         f"{': ' + str(src['reason']) if src.get('reason') else ''}. "
                         f"Treated as unknown, never as absence.")

    comparable = any(d.indian_frequency is not None and d.global_frequency is not None
                     for d in deltas)
    india_ok = bool(coverage.get("india_sources_ok"))
    global_ok = bool(coverage.get("global_sources_ok")) or (is_gene and comparable)
    rationale = [str(e) for e in assessment.get("evidence") or []]
    for extra in (assessment.get("cohort_basis"), assessment.get("gene_scan_note")):
        if extra:
            rationale.append(str(extra))

    comparison = ComparisonResult(
        status="ok" if comparable else ("no_data" if india_ok or global_ok else "error"),
        summary=summary,
        allele_frequency_deltas=deltas,
        coverage=CoverageComparison(indian_data_available=india_ok,
                                    global_data_available=global_ok,
                                    comparable=india_ok and global_ok and comparable,
                                    notes=cov_notes),
        evidence_assessment=EvidenceAssessment(
            confidence=_confidence(assessment, coverage, is_gene), rationale=rationale),
    )

    # --- evidence items
    evidence: list[EvidenceItem] = []
    for sig in assessment.get("signals") or []:
        name = str(sig.get("signal", "")).replace("_", " ").capitalize()
        statement = f"{name}: {sig.get('detail', '')}".rstrip(": ")
        evidence.append(EvidenceItem(
            kind="observation", statement=statement,
            derived_from=list(assessment.get("india_sources_used") or [])))
    if is_gene and scan:
        for v in (scan.get("protein_altering_divergent") or [])[:2]:
            fold = v.get("fold_change_vs_european")
            evidence.append(EvidenceItem(
                kind="observation",
                statement=(f"{_variant_name(v)} "
                           f"({v.get('consequence') or 'protein-altering'}) has MAF "
                           f"{v.get('maf_india')} in IndiGen vs "
                           f"{v.get('maf_european_annotated')} in European-ancestry data"
                           + (f" -- {fold}x." if fold else ".")),
                derived_from=["indigen"]))
        for v in (scan.get("india_enriched") or [])[:2]:
            evidence.append(EvidenceItem(
                kind="observation",
                statement=(f"{_variant_name(v)} is India-enriched: MAF "
                           f"{v.get('maf_india')} in IndiGen vs "
                           f"{v.get('maf_european_annotated')} in "
                           f"European-ancestry data."),
                derived_from=["indigen"]))
        if scan.get("caveat"):
            evidence.append(EvidenceItem(kind="research_direction",
                                         statement=str(scan["caveat"]),
                                         derived_from=["indigen"]))
    if assessment.get("allele_direction_ambiguous"):
        evidence.append(EvidenceItem(
            kind="caveat",
            statement=("At least one frequency lies near 0.5, so folding to MAF cannot "
                       "tell which allele each source reported. Verify the allele "
                       "direction before quoting the fold change."),
            derived_from=list(assessment.get("proxy_sources_used") or [])))
    for key in _GLOBAL_KEYS:
        src = sources.get(key) or {}
        if src.get("status") == "ok" and src.get("caveat"):
            evidence.append(EvidenceItem(kind="caveat", statement=str(src["caveat"]),
                                         derived_from=[key]))
    if "genomeindia" in (coverage.get("sources_failed") or []):
        evidence.append(EvidenceItem(
            kind="research_direction",
            statement=("Re-run this query once GenomeIndia (GI-DB) is reachable: "
                       f"it adds {COHORTS['genomeindia']['n_genomes']:,} "
                       "India-sampled genomes to the comparison."),
            derived_from=["genomeindia"]))

    # --- provenance
    accessed = str(result.get("timestamp") or "") or None
    prov: list[ProvenanceSource] = []
    for key, src in sources.items():
        cohort = COHORTS.get(key)
        detail = f"{cohort['n_genomes']:,} genomes" if cohort else None
        state = str(src.get("status"))
        if state != "ok":
            detail = f"{detail} · {state}" if detail else state
        prov.append(ProvenanceSource(
            provider_id=key, label=_label(key, src),
            kind=("indian_population" if key in _INDIA_KEYS
                  else "global_reference" if key in _GLOBAL_KEYS else "annotation"),
            dataset_version=detail, accessed_at=accessed, configured=True))
    resolver = "recoder" if kind in ("rsid", "variant") else "mygene"
    prov.append(ProvenanceSource(
        provider_id=resolver, label=service.SOURCE_LABELS[resolver],
        kind="annotation", dataset_version="query normalisation",
        accessed_at=accessed, configured=True))
    if result.get("literature") is not None:
        prov.append(ProvenanceSource(provider_id="pubmed",
                                     label=service.SOURCE_LABELS["pubmed"],
                                     kind="literature", accessed_at=accessed,
                                     url="https://pubmed.ncbi.nlm.nih.gov/",
                                     configured=True))

    # --- limitations
    limitations = [Limitation(code="research_prototype", message=SAFETY_NOTE)]
    if coverage.get("failure_notice"):
        limitations.append(Limitation(code="sources_unavailable",
                                      message=str(coverage["failure_notice"])))
    if assessment.get("method"):
        limitations.append(Limitation(code="method", message=str(assessment["method"])))
    limitations.append(Limitation(code="assembly",
                                  message=str(result.get("assembly") or "GRCh38")))

    return AnalyzeResponse(
        query=request,
        identity=identity,
        indian_population_data=indian,
        global_population_data=global_,
        comparison=comparison,
        evidence=evidence,
        literature=_literature(result.get("literature"), identity.resolved_query),
        provenance=Provenance(generated_at=datetime.now(UTC).isoformat(), sources=prov),
        limitations=limitations,
    )


@router.post("/analyze", response_model=AnalyzeResponse, tags=["query"])
def analyze(request: AnalyzeRequest) -> AnalyzeResponse:
    """Indian vs global comparison for the web frontend.

    Runs the same pipeline as /lookup. The query kind is detected by the
    normaliser, so `kind` is echoed back but not needed. Literature is fetched
    without PMC full text: the page shows titles and abstracts, and skipping the
    full-text download keeps a cold query inside the serverless time limit.
    """
    try:
        result = service.lookup(request.query.strip(), max_papers=6, fulltext=False)
    except Exception as exc:  # a source bug must not surface as a bare 500
        raise HTTPException(status_code=502,
                            detail=f"{type(exc).__name__}: {exc}") from exc
    return build(request, result)


@router.get("/analyze/stream", tags=["query"])
def analyze_stream(
    query: str = Query(..., min_length=1, max_length=200),
    kind: QueryKind = "auto",
) -> StreamingResponse:
    """The same comparison as POST /api/analyze, reported step by step.

    Sent as server-sent events so the Explore page can show how far along the
    lookup is. Three event names: `progress` for a completed pipeline step,
    `result` for the finished AnalyzeResponse, `failed` for a pipeline error.
    The failure event is deliberately not called `error`, which the browser's
    EventSource already uses for transport problems; the page has to tell a
    pipeline failure apart from a dropped connection to know whether retrying
    is worth anything.

    `lookup` is blocking, so it runs on its own thread and reports through a
    queue -- otherwise every event would arrive at once, after the work.
    """
    request = AnalyzeRequest(query=query.strip(), kind=kind)
    events: queue.Queue[tuple[str, Any] | None] = queue.Queue()

    def run() -> None:
        try:
            result = service.lookup(
                request.query, max_papers=6, fulltext=False,
                on_progress=lambda event: events.put(("progress", event)),
            )
            events.put(("result", build(request, result).model_dump(mode="json")))
        except Exception as exc:  # reported to the page, never a bare 500
            events.put(("failed", {"detail": f"{type(exc).__name__}: {exc}"}))
        finally:
            events.put(None)

    def stream() -> Iterator[str]:
        threading.Thread(target=run, daemon=True).start()
        while (item := events.get()) is not None:
            name, payload = item
            yield f"event: {name}\ndata: {json.dumps(payload)}\n\n"

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        # Without these a proxy is free to buffer the whole stream and deliver
        # the progress events alongside the result, which is no progress at all.
        headers={"cache-control": "no-store", "x-accel-buffering": "no"},
    )
