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
import math
import queue
import threading
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app import service
from app.analysis.gene_scan import log2_fold_changes
from app.config import COHORTS, SAFETY_NOTE

router = APIRouter()

QueryKind = Literal["gene", "variant", "rsid", "auto"]
ProviderStatus = Literal["ok", "not_configured", "no_data", "unsupported_query", "error"]
Direction = Literal["higher_in_indian", "higher_in_global", "similar", "unknown"]


# --- contract models (mirror src/lib/types.ts one-for-one) -------------------
class AnalyzeRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=200)
    kind: QueryKind = "auto"


class LeadVariant(BaseModel):
    """For a gene: the variant heading the India-vs-Europe ranking."""
    rsid: str | None = None
    chromosome: str | None = None
    position: int | None = None
    reference_allele: str | None = None
    alternate_allele: str | None = None
    consequence: str | None = None
    clinvar: str | None = None
    india_frequency: float | None = None
    european_frequency: float | None = None
    reason: str


class GenomicIdentity(BaseModel):
    resolved_query: str
    kind: Literal["gene", "variant", "rsid", "region"]
    gene_symbol: str | None = None
    gene_name: str | None = None
    rsid: str | None = None
    chromosome: str | None = None
    position: int | None = None
    #: Last base of a gene or region; None for a single variant.
    end: int | None = None
    reference_allele: str | None = None
    alternate_alleles: list[str] = Field(default_factory=list)
    assembly: str | None = None
    #: Variants the Indian catalogue holds inside a gene or region.
    variant_count: int | None = None
    lead_variant: LeadVariant | None = None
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
    #: What the row is: consequence, protein change, ClinVar statement.
    note: str | None = None


class PopulationFrequency(BaseModel):
    population: str
    group: Literal["india", "diaspora", "global", "continental"]
    source: str
    frequency: float | None = None
    allele_count: int | None = None
    allele_number: int | None = None
    status: ProviderStatus
    note: str | None = None


class AlleleProfile(BaseModel):
    """One allele's frequency in every population a source reported it for."""
    variant: str
    allele: str
    basis: str
    rows: list[PopulationFrequency]


class PopulationCoverage(BaseModel):
    """One named population on one side of the comparison, and its state.

    The population-context panel used to show three yes/no cells, which said
    that evidence existed without ever saying *for whom*. These rows are what
    the panel needs in order to name the Indian cohorts and the global regions
    that actually answered, and the ones that did not.
    """
    label: str
    source: str
    scope: Literal["indian", "diaspora", "global", "continental"]
    #: Sampled inside India, as opposed to a South Asian diaspora cohort.
    sampled_in_india: bool = False
    frequency: float | None = None
    sample_size: int | None = None
    status: ProviderStatus = "ok"
    note: str | None = None


class CoverageComparison(BaseModel):
    indian_data_available: bool
    global_data_available: bool
    comparable: bool
    #: India-sampled cohorts behind the Indian column.
    indian_populations: list[PopulationCoverage] = Field(default_factory=list)
    #: Global and continental groups behind the reference column, diaspora
    #: South Asian cohorts among them and labelled as such.
    global_populations: list[PopulationCoverage] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class EvidenceAssessment(BaseModel):
    confidence: Literal["unknown", "low", "moderate", "high"]
    rationale: list[str] = Field(default_factory=list)


class ComparisonResult(BaseModel):
    status: ProviderStatus
    summary: str
    #: What the deltas' non-Indian column holds.
    reference_label: str = "Global"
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
    allele_profile: AlleleProfile | None = None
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

_INDIA_KEYS = ("indigen", "csir_alu", "indigen_vcf")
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
    # "Similar" needs both alleles within 25%: near fixation the common allele's
    # ratio is always ~1 (88.9% vs 93.7% is 0.95x) while the other allele's
    # (11.1% vs 6.3%) is 1.76x.
    ratios = log2_fold_changes(indian, other)
    direction: Direction
    if diff < SIMILAR_ABS_DIFF or all(abs(r) <= math.log2(1.25) for r in ratios):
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


#: Protein-altering variants guaranteed a row even when a common non-coding
#: variant has a wider gap: a stop-gain at 0.6% is worth seeing.
MAX_PROTEIN_ALTERING_ROWS = 4


def _gene_rows(scan: dict[str, Any]) -> list[dict[str, Any]]:
    """The widest India-vs-Europe gaps, plus the leading protein-altering ones,
    de-duplicated and sorted by one stated metric -- the absolute difference --
    so each row down the table is a smaller gap than the one above it."""
    seen: set[tuple[Any, Any, Any]] = set()
    rows: list[dict[str, Any]] = []
    picks = ((scan.get("protein_altering_divergent") or [])[:MAX_PROTEIN_ALTERING_ROWS]
             + (scan.get("top_divergent") or []))
    for v in picks:
        ident = (v.get("rsid") or v.get("pos"), v.get("ref"), v.get("alt"))
        if ident in seen or v.get("divergence") is None:
            continue
        seen.add(ident)
        rows.append(v)
        if len(rows) >= MAX_GENE_ROWS:
            break
    rows.sort(key=lambda v: -float(v["divergence"]))
    return rows


def _variant_name(v: dict[str, Any]) -> str:
    name = v.get("rsid") or f"{v.get('chrom')}:{v.get('pos')}"
    if v.get("ref") and v.get("alt"):
        name += f" {v['ref']}>{v['alt']}"
    return str(name)


def _protein_change(aa_change: Any) -> str | None:
    """'CYP2C19:NM_000769:exon5:c.G681A:p.P227P,...' -> 'p.P227P'."""
    for part in str(aa_change or "").replace(",", ":").split(":"):
        if part.startswith("p."):
            return part
    return None


def _european_frequency(v: dict[str, Any]) -> tuple[float | None, bool]:
    """The European figure for one scanned variant, and whether it is live.

    The live 1000 Genomes EUR frequency wins where the row was cross-referenced
    through the Ensembl variation endpoint; otherwise the annotation carried
    inside the IndiGen record stands. The caller is told which it got, because
    a reader weighs the two differently.
    """
    live = v.get("af_1000g_eur")
    if live is not None:
        return float(live), True
    annotated = v.get("af_european_annotated")
    return (float(annotated) if annotated is not None else None), False


def _row_note(v: dict[str, Any]) -> str | None:
    parts = [str(v.get("consequence") or v.get("region") or "").strip()]
    parts.append(_protein_change(v.get("aa_change")) or "")
    if v.get("clinvar"):
        parts.append(f"ClinVar: {v['clinvar']}")
    if v.get("af_1000g_eur") is not None:
        sas = v.get("af_1000g_sas")
        parts.append("1000G EUR live"
                     + (f", SAS diaspora {sas:.1%}" if sas is not None else ""))
    if v.get("diaspora_check"):
        parts.append(f"check: {v['diaspora_check']}")
    linked = v.get("linked_variants") or []
    if linked:
        parts.append(f"+{len(linked)} variant{'s' if len(linked) > 1 else ''} "
                     f"with matching frequencies (likely one haplotype)")
    return " · ".join(p for p in parts if p) or None


def _pct(x: Any) -> str:
    return "n/a" if x is None else f"{float(x):.1%}"


# --- allele profile ----------------------------------------------------------
#: gnomAD groups shown individually, in display order.
_GNOMAD_CONTINENTAL = ("NFE", "AFR", "EAS", "AMR", "MID")
#: 1000 Genomes super-populations, used when gnomAD has not answered.
_1KG_CONTINENTAL = ("EUR", "AFR", "EAS", "AMR")


def _india_row(key: str, src: dict[str, Any] | None, alt: str,
               own: dict[str, Any] | None = None) -> PopulationFrequency | None:
    """An India-sampled cohort's frequency for `alt`. `own` is a frequency
    already in hand (a gene scan record); otherwise it is read from the source."""
    cohort = COHORTS.get(key)
    if src is None and own is None:
        return None
    name = cohort["name"] if cohort else key
    label = _label(key, src or {})
    if own is None:
        own = next((f for f in (src or {}).get("frequencies") or []
                    if f.get("allele") == alt and f.get("af") is not None), None)
    if own is not None:
        return PopulationFrequency(
            population=name, group="india", source=label,
            frequency=own.get("af"), allele_count=own.get("ac"),
            allele_number=own.get("an"), status="ok",
            note=f"{cohort['n_genomes']:,} genomes sampled in India" if cohort else None)
    status = _status(src or {})
    if status == "ok":  # the source answered, but not for this allele
        status = "no_data"
    return PopulationFrequency(
        population=name, group="india", source=label, status=status,
        note=str((src or {}).get("reason") or "no frequency reported for this allele"))


def _gnomad_rows(src: dict[str, Any], alt: str) -> list[PopulationFrequency]:
    """gnomAD exomes and genomes summed, as the gnomAD browser does: the two
    are separate samples, so their allele counts add."""
    if src.get("status") != "ok" or src.get("alt") != alt:
        return []
    by_pop: dict[str, tuple[int, int]] = {}
    labels: dict[str, str] = {}
    for f in src.get("frequencies") or []:
        if f.get("ac") is None or not f.get("an"):
            continue
        pop = str(f["population"])
        ac, an = by_pop.get(pop, (0, 0))
        by_pop[pop] = (ac + int(f["ac"]), an + int(f["an"]))
        labels[pop] = str(f.get("label") or pop)

    def row(group: Literal["diaspora", "global", "continental"], name: str,
            ac: int, an: int, note: str | None = None) -> PopulationFrequency:
        return PopulationFrequency(population=name, group=group, source="gnomAD v4",
                                   frequency=ac / an, allele_count=ac,
                                   allele_number=an, status="ok", note=note)

    out: list[PopulationFrequency] = []
    totals = [t for t in (src.get("totals") or {}).values() if t.get("an")]
    if totals:
        ac = sum(int(t["ac"]) for t in totals)
        an = sum(int(t["an"]) for t in totals)
        out.append(row("global", "gnomAD, all samples", ac, an,
                       "exomes and genomes combined"))
    if "SAS" in by_pop:
        ac, an = by_pop["SAS"]
        out.append(row("diaspora", "South Asian (gnomAD)", ac, an,
                       "mostly sampled outside India"))
    for pop in _GNOMAD_CONTINENTAL:
        if pop in by_pop:
            ac, an = by_pop[pop]
            out.append(row("continental", f"{labels[pop]} (gnomAD)", ac, an))
    return out


def _thousand_genomes_rows(src: dict[str, Any], alt: str,
                           continental: bool) -> list[PopulationFrequency]:
    if src.get("status") != "ok":
        return []
    per_pop: dict[str, dict[str, float]] = {}
    for f in src.get("frequencies") or []:
        if f.get("source") == "1000G" and f.get("af") is not None:
            per_pop.setdefault(str(f["population"]), {})[str(f.get("allele"))] = f["af"]

    def freq(pop: str) -> float | None:
        alleles = per_pop.get(pop)
        if not alleles:
            return None
        if alt in alleles:
            return alleles[alt]
        # Ensembl lists only the alleles a population carries. When the listed
        # ones already sum to 1, the ALT was simply not observed there.
        return 0.0 if sum(alleles.values()) >= 0.999 else None

    wanted: list[tuple[str, Literal["diaspora", "global", "continental"], str]] = [
        ("ALL", "global", "1000 Genomes, all samples"),
        ("SAS", "diaspora", "South Asian diaspora (1000 Genomes)"),
    ]
    if continental:
        wanted += [(p, "continental", f"{_SUPERPOP[p]} (1000 Genomes)")
                   for p in _1KG_CONTINENTAL]
    out = []
    for pop, group, name in wanted:
        value = freq(pop)
        if value is not None:
            out.append(PopulationFrequency(
                population=name, group=group, source="1000 Genomes (Ensembl)",
                frequency=value, status="ok",
                note="GIH, PJL, BEB, STU, ITU: none sampled in India"
                if pop == "SAS" else None))
    return out


def _allele_profile(variant: str, alt: str | None, basis: str,
                    india: list[PopulationFrequency | None],
                    global_sources: dict[str, dict[str, Any]]) -> AlleleProfile | None:
    if not alt:
        return None
    gnomad_rows = _gnomad_rows(global_sources.get("gnomad") or {}, alt)
    kg_rows = _thousand_genomes_rows(global_sources.get("1000genomes") or {}, alt,
                                     continental=not any(r.group == "continental"
                                                         for r in gnomad_rows))
    rows = [r for r in india if r is not None] + gnomad_rows + kg_rows
    if not any(r.frequency is not None for r in rows):
        return None
    order = {"india": 0, "diaspora": 1, "global": 2, "continental": 3}
    # Within a group, sources with a figure first; otherwise source order.
    rows.sort(key=lambda r: (order[r.group], r.frequency is None))
    return AlleleProfile(variant=variant, allele=alt, basis=basis, rows=rows)


#: IndiGen's 1,029 genomes give an allele number of about 2,058 at a
#: well-covered site. Requiring more than the only India-sampled cohort can
#: supply would cap every result at "moderate" for a reason that has nothing to
#: do with the query, so the bar is set where a site is genuinely well called:
#: three quarters of the cohort's chromosomes.
GOOD_INDIA_ALLELE_NUMBER = 1500
#: Below this the frequency rests on a few hundred chromosomes.
WEAK_INDIA_ALLELE_NUMBER = 400

#: Ranked, comparable variants a gene scan needs before its ranking is read as
#: a property of the gene rather than of a handful of records.
GENE_RANKED_FOR_CONFIDENCE = 25
#: Ranked rows carrying a live 1000 Genomes frequency, not just the annotation.
GENE_LIVE_XREF_FOR_CONFIDENCE = 5


def _gene_confidence(scan: dict[str, Any],
                     coverage: dict[str, Any]) -> Literal["unknown", "low",
                                                          "moderate", "high"]:
    """How far a gene's per-variant ranking can be trusted.

    A gene used to be pinned at "low" unconditionally, on the grounds that its
    European column was a static annotation rather than live cohort data. That
    is no longer what happens: the ranked rows are cross-referenced against
    1000 Genomes through the Ensembl REST API, so the confidence can be read
    off what the run actually achieved -- how many of the gene's variants could
    be compared at all, and how many of the rows on screen carry a live figure.
    """
    if not coverage.get("india_queried") or not scan:
        return "unknown"
    ranked = int(scan.get("n_ranked") or 0)
    if not ranked:
        return "unknown"
    live = int((scan.get("live_cross_reference") or {}).get("n_cross_referenced") or 0)
    global_ok = bool(coverage.get("global_sources_ok"))

    if (global_ok and ranked >= GENE_RANKED_FOR_CONFIDENCE
            and live >= GENE_LIVE_XREF_FOR_CONFIDENCE):
        return "high"
    if global_ok and (live or ranked >= GENE_RANKED_FOR_CONFIDENCE):
        return "moderate"
    return "low"


def _confidence(assessment: dict[str, Any], coverage: dict[str, Any],
                is_gene: bool, scan: dict[str, Any] | None = None
                ) -> Literal["unknown", "low", "moderate", "high"]:
    if is_gene:
        return _gene_confidence(scan or {}, coverage)
    label = assessment.get("label")
    if label == "INSUFFICIENT_DATA":
        return "unknown"
    if label in ("PROXY_ONLY", "ABSENT_FROM_INDIAN_PANELS"):
        # One side of the comparison is missing outright.
        return "low"
    fc = assessment.get("frequencies_compared") or {}
    india_an = fc.get("india_allele_number") or 0
    has_reference = (fc.get("european_ancestry_maf") is not None
                     or fc.get("global_maf") is not None)
    if not has_reference or india_an < WEAK_INDIA_ALLELE_NUMBER:
        return "low"
    if (not coverage.get("india_sources_failed")
            and not assessment.get("allele_direction_ambiguous")
            and india_an >= GOOD_INDIA_ALLELE_NUMBER
            and fc.get("european_ancestry_maf") is not None):
        return "high"
    return "moderate"


#: AlleleProfile group -> the scope the population-context panel files it under.
_PROFILE_SCOPE: dict[str, Literal["indian", "diaspora", "global", "continental"]] = {
    "india": "indian", "diaspora": "diaspora",
    "global": "global", "continental": "continental",
}


def _coverage_populations(
    profile: AlleleProfile | None,
    indian: list[PopulationEvidence],
    global_: list[PopulationEvidence],
) -> tuple[list[PopulationCoverage], list[PopulationCoverage]]:
    """The named populations behind each side of the comparison.

    An allele profile is the better source when there is one: its rows are the
    same allele measured in every population that reported it, so they name the
    Indian cohorts and the global regions and carry a frequency for each. A
    gene without a lead variant has no such profile, and then the provider
    evidence is used instead -- it still names who answered, which is the part
    the panel exists to show.
    """
    if profile is not None:
        india_rows = [
            PopulationCoverage(
                label=r.population, source=r.source,
                scope=_PROFILE_SCOPE[r.group],
                sampled_in_india=r.group == "india",
                frequency=r.frequency,
                sample_size=(r.allele_number // 2) if r.allele_number else None,
                status=r.status, note=r.note)
            for r in profile.rows if r.group == "india"
        ]
        other_rows = [
            PopulationCoverage(
                label=r.population, source=r.source,
                scope=_PROFILE_SCOPE[r.group], sampled_in_india=False,
                frequency=r.frequency,
                sample_size=(r.allele_number // 2) if r.allele_number else None,
                status=r.status, note=r.note)
            for r in profile.rows if r.group != "india"
        ]
        if india_rows or other_rows:
            return india_rows, other_rows

    def from_evidence(rows: list[PopulationEvidence],
                      indian_side: bool) -> list[PopulationCoverage]:
        out: list[PopulationCoverage] = []
        for ev in rows:
            best = max((f.frequency for f in ev.frequencies
                        if f.frequency is not None), default=None)
            scope: Literal["indian", "diaspora", "global", "continental"] = (
                "indian" if ev.population_scope == "indian"
                else "diaspora" if ev.population_scope == "other" else "global")
            out.append(PopulationCoverage(
                label=ev.population_label, source=ev.provider_label,
                scope=scope, sampled_in_india=indian_side and scope == "indian",
                frequency=best, sample_size=ev.sample_size,
                status=ev.status, note=ev.message))
        return out

    return from_evidence(indian, True), from_evidence(global_, False)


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
    lead: dict[str, Any] | None = result.get("lead_variant") if scan else None
    lead_sources: dict[str, dict[str, Any]] = (lead or {}).get("sources") or {}
    kind = str(result.get("query_type") or nq.get("kind") or "gene")
    is_gene = kind in ("gene", "region")

    # --- identity
    gene_info = nq.get("gene") or {}
    notes = [str(n) for n in nq.get("notes") or []]
    alts = [str(a["allele"]) for a in nq.get("alternate_alleles") or []
            if a.get("allele")]
    symbol = result.get("gene_symbol") or nq.get("gene_symbol")
    ranked_total = (scan or {}).get("n_ranked") or 0
    lead_variant = None
    if lead:
        lead_variant = LeadVariant(
            rsid=lead.get("rsid"),
            chromosome=str(lead.get("chrom") or "").removeprefix("chr") or None,
            position=int(lead["pos"]) if lead.get("pos") else None,
            reference_allele=lead.get("ref"), alternate_allele=lead.get("alt"),
            consequence=_row_note({**lead, "clinvar": None}),
            clinvar=lead.get("clinvar"),
            india_frequency=lead.get("af_india"),
            european_frequency=_european_frequency(lead)[0],
            reason=("Largest India-vs-Europe allele-frequency gap among the "
                    + ("variants with a ClinVar, coding or UTR annotation, of the "
                       if scan and scan.get("lead_basis") == "annotated" else "")
                    + f"{ranked_total:,} variants in {symbol or 'this gene'} with "
                      f"both frequencies"),
        )
    in_gene_count = None
    if scan:
        in_gene_count = int(scan.get("n_variants_in_catalogue") or 0) - int(
            scan.get("n_outside_gene") or 0)
        if scan.get("n_outside_gene"):
            notes.append(
                f"The Indian catalogue returned {scan['n_variants_in_catalogue']:,} "
                f"variants for this query; {scan['n_outside_gene']:,} of them lie in "
                f"the intergenic flank and are counted but not ranked.")
    start, end = nq.get("start"), nq.get("end")
    eg = sources.get("ensembl_gene") or {}
    if kind == "gene" and eg.get("status") == "ok" and eg.get("start"):
        # MyGene's span can include read-through transcripts; Ensembl's
        # canonical GRCh38 gene span is what a genome browser shows.
        start, end = eg["start"], eg.get("end")
    if not is_gene or end == start:
        end = None
    identity = GenomicIdentity(
        resolved_query=str(nq.get("canonical") or request.query),
        kind=kind if kind in ("gene", "variant", "rsid", "region") else "gene",  # type: ignore[arg-type]
        gene_symbol=symbol,
        gene_name=gene_info.get("name"),
        rsid=nq.get("rsid"),
        chromosome=nq.get("chrom"),
        position=(start if is_gene else None) or nq.get("pos") or nq.get("start"),
        end=end,
        reference_allele=nq.get("ref"),
        alternate_alleles=alts or ([nq["alt"]] if nq.get("alt") else []),
        assembly=nq.get("assembly") or "GRCh38",
        variant_count=in_gene_count,
        lead_variant=lead_variant,
        # "ambiguous" resolved (to several ALTs); the message says which was used.
        status="no_data" if nq.get("status") == "unresolved" else "ok",
        message=" ".join(notes) or None,
    )

    # --- population evidence
    # A gene's lead variant may bring a global source the gene query never asked.
    sources = {**sources, **{k: v for k, v in lead_sources.items() if k not in sources}}
    indian: list[PopulationEvidence] = []
    global_: list[PopulationEvidence] = []
    for key, src in sources.items():
        if key in _INDIA_KEYS:
            if is_gene and src.get("status") == "ok" and key != "csir_alu":
                # A gene has hundreds of variants, not one allele split, so the
                # card shows the lead variant and the table compares the rest.
                total = src.get("variants_total") or len(src.get("variants") or [])
                cohort = COHORTS.get(key)
                own = lead if lead and key == "indigen" else None
                where = identity.gene_symbol or "this region"
                indian.append(PopulationEvidence(
                    provider_id=key, provider_label=_label(key, src),
                    population_label=cohort["name"] if cohort else _label(key, src),
                    population_scope="indian",
                    sample_size=(int(own["an_india"]) // 2 if own and own.get("an_india")
                                 else cohort["n_genomes"] if cohort else None),
                    dataset_version=(f"lead variant {_variant_name(own)}"
                                     if own else None),
                    frequencies=([AlleleFrequency(
                        allele=str(own.get("alt")), frequency=own.get("af_india"),
                        allele_count=own.get("ac_india"),
                        allele_number=own.get("an_india"))] if own else []),
                    status="ok",
                    message=(f"{total:,} variants catalogued for {where}. "
                             + (f"Shown: the lead variant, {_variant_name(own)}. "
                                if own else "")
                             + "The table below compares the most divergent "
                               "variant by variant."),
                ))
            else:
                indian.extend(_population_evidence(key, src, "indian"))
        elif key in _GLOBAL_KEYS:
            live = lead_sources.get(key)
            if is_gene and live:
                # The lead variant, cross-referenced live.
                for ev in _population_evidence(key, live, "global"):
                    if ev.status == "ok":
                        ev.message = (f"Lead variant {_variant_name(lead or {})}, "
                                      f"fetched live. {ev.message or ''}").strip()
                    global_.append(ev)
            else:
                global_.extend(_population_evidence(key, src, "global"))
    # Sources that answered go first: the side-by-side panel shows entry [0].
    indian.sort(key=lambda e: e.status != "ok")
    global_.sort(key=_global_priority)

    # --- allele profile: one allele, every population that reported it.
    # Built before the comparison because the population-context panel is
    # exactly this table, read as "who is behind each column".
    profile: AlleleProfile | None = None
    if is_gene and lead:
        alt = str(lead.get("alt") or "")
        profile = _allele_profile(
            _variant_name(lead), alt,
            (f"The {alt} allele of {_variant_name(lead)}, the lead variant of "
             f"{identity.gene_symbol or 'this gene'}. The Indian figure is "
             f"IndiGen's own count; the others were fetched live for this variant."),
            [_india_row("indigen", sources.get("indigen"), alt, own={
                "af": lead.get("af_india"), "ac": lead.get("ac_india"),
                "an": lead.get("an_india")})],
            lead_sources)
    elif not is_gene and nq.get("alt"):
        alt = str(nq["alt"])
        name = identity.rsid or identity.resolved_query
        if identity.reference_allele:
            name += f" {identity.reference_allele}>{alt}"
        profile = _allele_profile(
            name, alt,
            f"How common the {alt} allele is in each population that reported it.",
            [_india_row(k, sources.get(k), alt) for k in _INDIA_KEYS
             if k in sources and k != "csir_alu"],
            sources)

    # --- comparison
    cov_notes = [str(coverage["verdict"])] if coverage.get("verdict") else []
    reference_label = "Global"
    if is_gene and scan:
        rows = _gene_rows(scan)
        # Both columns are the same ALT allele, so no folding is needed. Where
        # the row was cross-referenced against 1000 Genomes the live European
        # figure is used and the ratio recomputed from it; otherwise the
        # annotation carried inside the IndiGen record stands, with the scan's
        # own fold change. That one is left empty where the European frequency
        # is too small to divide by: a 1,500x ratio off a near-zero denominator
        # would say more about noise than about India.
        deltas = []
        for v in rows:
            eur, is_live = _european_frequency(v)
            if is_live:
                d = _delta(_variant_name(v), v.get("af_india"), eur)
            else:
                d = _delta(_variant_name(v), v.get("af_india"), eur,
                           v.get("fold_change_vs_european"), use_given_fold=True)
            d.note = _row_note(v)
            deltas.append(d)
        reference_label = "European"
        n_live = int((scan.get("live_cross_reference") or {})
                     .get("n_cross_referenced") or 0)
        cov_notes.append(
            "For a gene, each row is one variant's ALT allele. The European "
            "column is the live 1000 Genomes EUR frequency wherever the row "
            "carries one — Ensembl lists the gene's variants via /overlap/id "
            "and the ranked ones are fetched from the variation endpoint — and "
            "otherwise the European-ancestry frequency annotated inside that "
            f"IndiGen record. {n_live} of the ranked rows were cross-referenced "
            "live in this run. Rows are sorted by the absolute difference, "
            "largest first.")
        summary = (f"{scan.get('n_variants_in_catalogue', 0):,} catalogued variants "
                   f"scanned; {scan.get('n_comparable_to_european', 0):,} could be "
                   f"compared with European-ancestry data and "
                   f"{scan.get('n_india_enriched', 0):,} are common in India but "
                   f"near-absent in Europe.")
        if lead:
            annotated = scan.get("lead_basis") == "annotated"
            clin = f", ClinVar: {lead['clinvar']}" if lead.get("clinvar") else ""
            what = lead.get("consequence") or lead.get("region")
            lead_eur, lead_live = _european_frequency(lead)
            summary = (f"Lead variant {_variant_name(lead)}"
                       + (f" ({what}{clin})" if annotated and what else "")
                       + f": {_pct(lead.get('af_india'))} in IndiGen against "
                       + f"{_pct(lead_eur)} in "
                       + ("live 1000 Genomes EUR" if lead_live
                          else "European-ancestry annotation")
                       + ", the widest gap "
                       + ("among annotated variants " if annotated else "")
                       + f"in {identity.gene_symbol or 'this gene'}. " + summary)
        summary += (" No single transferability score is given for a gene: "
                    "pooling its variants into one frequency would describe nothing.")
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

    india_pops, global_pops = _coverage_populations(profile, indian, global_)

    comparable = any(d.indian_frequency is not None and d.global_frequency is not None
                     for d in deltas)
    # A side is available when a source answered for it, or when a population
    # row on that side carries a frequency. The second half matters for a gene:
    # the lead variant's live 1000 Genomes rows are real global evidence even
    # in a run where a provider-level probe came back empty.
    india_ok = (bool(coverage.get("india_sources_ok"))
                or any(p.frequency is not None for p in india_pops))
    global_ok = (bool(coverage.get("global_sources_ok")) or (is_gene and comparable)
                 or any(p.frequency is not None for p in global_pops))
    rationale = [str(e) for e in assessment.get("evidence") or []]
    for extra in (assessment.get("cohort_basis"), assessment.get("gene_scan_note")):
        if extra:
            rationale.append(str(extra))

    comparison = ComparisonResult(
        status="ok" if comparable else ("no_data" if india_ok or global_ok else "error"),
        summary=summary,
        reference_label=reference_label,
        allele_frequency_deltas=deltas,
        coverage=CoverageComparison(indian_data_available=india_ok,
                                    global_data_available=global_ok,
                                    comparable=india_ok and global_ok and comparable,
                                    indian_populations=india_pops,
                                    global_populations=global_pops,
                                    notes=cov_notes),
        evidence_assessment=EvidenceAssessment(
            confidence=_confidence(assessment, coverage, is_gene, scan),
            rationale=rationale),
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
        stated: set[str] = set()
        for v in (scan.get("protein_altering_divergent") or [])[:2]:
            fold = v.get("fold_change_vs_european")
            stated.add(_variant_name(v))
            note = _row_note({**v, "linked_variants": None})
            eur, from_1kg = _european_frequency(v)
            evidence.append(EvidenceItem(
                kind="observation",
                statement=(f"{_variant_name(v)} ({note or 'protein-altering'}) "
                           f"is at {_pct(v.get('af_india'))} in IndiGen vs "
                           f"{_pct(eur)} in "
                           + ("live 1000 Genomes EUR data" if from_1kg
                              else "European-ancestry annotation")
                           + (f", {fold}x." if fold else ".")),
                derived_from=(["indigen", "1000genomes"] if from_1kg
                              else ["indigen"])))
        for v in [v for v in scan.get("india_enriched") or []
                  if _variant_name(v) not in stated][:2]:
            eur = _european_frequency(v)[0]
            evidence.append(EvidenceItem(
                kind="observation",
                statement=(f"{_variant_name(v)} is India-enriched: "
                           f"{_pct(v.get('af_india'))} in IndiGen, "
                           + (f"{_pct(eur)} in European-ancestry data."
                              if eur is not None else
                              "with no European-ancestry frequency in any "
                              "annotation source.")),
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
    # --- provenance
    accessed = str(result.get("timestamp") or "") or None
    prov: list[ProvenanceSource] = []
    for key, src in sources.items():
        cohort = COHORTS.get(key)
        detail = f"{cohort['n_genomes']:,} genomes" if cohort else None
        if key in lead_sources:
            src = lead_sources[key]
            detail = f"{detail} · lead variant" if detail else "lead variant"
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
        allele_profile=profile,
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
