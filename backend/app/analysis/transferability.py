"""Representation / transferability assessment.

What this measures, precisely
-----------------------------
Given normalised allele frequencies from global panels and from India-sampled
panels, it answers two separable questions:

  1. REPRESENTATION - is this variant in an India-sampled resource at all?
     If it is not, tools trained on global panels cannot carry a weight for it,
     and imputation panels cannot impute it.

  2. TRANSFERABILITY - when it *is* present in both, how far apart are the
     frequencies? A European-derived polygenic weight or imputation prior
     assumes the European frequency. The wider the gap, the worse that
     assumption travels.

Allele-direction handling
-------------------------
Sources disagree on which allele they report: Ensembl gives a row per allele,
gnomAD reports the ALT allele, and IndiGen's ANNOVAR columns mix ALT and minor
allele frequencies. Comparing an ALT frequency of 0.95 against a MAF of 0.05
would manufacture a 19-fold "divergence" out of a bookkeeping difference. All
is therefore folded to MAF -- ``min(af, 1 - af)`` -- before any comparison, and
the fold changes below are MAF fold changes.

A separate check ``allele_direction_ambiguous`` fires where folding genuinely
cannot disambiguate: a frequency near 0.5 on a row whose source did not name
the allele it belongs to. Every source read here does name it, so in practice
the flag marks a real gap rather than every common variant.

This is a research heuristic over aggregate public data. It is not a clinical
instrument and it produces no prediction about any individual.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from app.config import COHORTS
from app.sources.base import Frequency

# Population codes that stand in for "European ancestry", the de-facto default
# on which most published PRS and imputation panels are built.
EUR_CODES = {"EUR", "CEU", "GBR", "FIN", "IBS", "TSI", "NFE"}
# Diaspora South-Asian proxies. Not sampled in India.
SAS_PROXY_CODES = {"SAS", "GIH", "PJL", "BEB", "STU", "ITU"}

# A variant below this MAF in a reference panel imputes poorly in practice.
RARE_MAF = 0.01
# Below this allele number, an absence claim is not worth much.
MIN_TRUSTWORTHY_AN = 400

LABELS = {
    "WELL_REPRESENTED": "Well represented; global tools likely transfer acceptably",
    "MODERATE_DIVERGENCE": ("Represented, but frequencies diverge; "
                            "check before reusing global weights"),
    "POORLY_TRANSFERABLE": ("Strong frequency divergence; "
                            "global weights likely mis-calibrated for Indian cohorts"),
    "INDIA_ENRICHED": ("Common in India, near-absent globally; "
                       "likely missing from Eurocentric tools entirely"),
    "ABSENT_FROM_INDIAN_PANELS": ("Not reported in the India-sampled resources "
                                  "that answered"),
    "PROXY_ONLY": "No India-sampled data; only diaspora proxies available",
    "INSUFFICIENT_DATA": "Not enough evidence to assess",
    "GENE_SCAN": "Gene/region query - see the per-variant scan, not a pooled score",
}


def _maf(af: float | None) -> float | None:
    if af is None:
        return None
    return min(af, 1.0 - af)


def _pick(freqs: list[Frequency],
          predicate: Callable[[Frequency], bool]) -> list[Frequency]:
    return [f for f in freqs if f.af is not None and predicate(f)]


def _weighted_maf(freqs: list[Frequency]) -> tuple[float | None, int | None, list[str]]:
    """MAF pooled over the given rows, weighted by allele number where known."""
    mafs: list[float] = []
    weighted: list[tuple[float, int]] = []
    for f in freqs:
        if f.af is None:
            continue
        maf = min(f.af, 1.0 - f.af)
        mafs.append(maf)
        if f.an:
            weighted.append((maf, f.an))
    if not mafs:
        return None, None, []
    labels = sorted({f.source for f in freqs if f.af is not None})
    if weighted:
        total_an = sum(an for _, an in weighted)
        return sum(m * an for m, an in weighted) / total_an, total_an, labels
    return sum(mafs) / len(mafs), None, labels


def cohort_basis(coverage: dict[str, Any]) -> str:
    """One sentence naming the cohorts actually behind the numbers.

    "IndiGen unavailable" tells a reader what is missing. It does not tell them
    what the figure they are looking at is built on, which is the thing they
    need in order to weigh it. An assessment resting on IndiGen's 1,029
    India-sampled genomes is a different object from one resting on nothing,
    and that belongs on screen rather than in a footnote.
    """
    def describe(keys: list[str]) -> list[str]:
        out: list[str] = []
        for key in keys:
            cohort = COHORTS.get(key)
            out.append(f"{cohort['name']} ({cohort['n_genomes']:,} genomes)"
                       if cohort else key)
        return out

    used = describe(coverage.get("india_sources_ok") or [])
    missing = describe(coverage.get("india_sources_failed") or [])

    if not used and not missing:
        return "No India-sampled resource was queried."
    if not used:
        return ("No India-sampled resource could be queried: "
                + ", ".join(missing) + " unavailable.")

    sentence = "Based on " + " and ".join(used) + "."
    if missing:
        total = sum(COHORTS[k]["n_genomes"] for k in
                    (coverage.get("india_sources_ok") or [])
                    + (coverage.get("india_sources_failed") or [])
                    if k in COHORTS)
        sentence += (f" {' and '.join(missing)} could not be queried, so this "
                     f"rests on part of the {total:,} India-sampled genomes "
                     f"otherwise available.")
    return sentence


def _fold_change(a: float | None, b: float | None) -> float | None:
    """log2(a / b), floored so a zero frequency does not produce infinity."""
    if a is None or b is None:
        return None
    floor = 1e-5
    return math.log2(max(a, floor) / max(b, floor))


def assess(
    frequencies: list[Frequency],
    coverage: dict[str, Any],
    *,
    query: str,
    query_type: str,
) -> dict[str, Any]:
    india = _pick(frequencies, lambda f: f.sampled_in_india)
    eur = _pick(frequencies, lambda f: f.population in EUR_CODES)
    proxy = _pick(frequencies, lambda f: f.population in SAS_PROXY_CODES
                  and not f.sampled_in_india)

    # "Global panel MAF" is the number an imputation panel or a global PRS
    # effectively sees. Prefer a genuine cohort-wide row (1000G "ALL"); only
    # fall back to pooling continental groups, which over-weights whichever
    # continents a panel happens to have sequenced most deeply.
    glob = _pick(frequencies, lambda f: f.population == "ALL")
    global_basis: str | None = "cohort-wide (1000G ALL)"
    if not glob:
        glob = _pick(frequencies, lambda f: f.scope == "global")
        global_basis = "pooled continental groups (no cohort-wide row available)"

    india_maf, india_an, india_sources = _weighted_maf(india)
    eur_maf, eur_an, _ = _weighted_maf(eur)
    proxy_maf, proxy_an, proxy_sources = _weighted_maf(proxy)
    global_maf, _, _ = _weighted_maf(glob)
    if global_maf is None:
        global_basis = None

    signals: list[dict[str, Any]] = []
    evidence: list[str] = []

    # --- guard: a gene or region is not one frequency -------------------------
    # Pooling every variant in a gene into a single MAF produces a number that
    # describes nothing, and scoring it would be a fabricated finding. Gene and
    # region queries are answered by the per-variant scan instead.
    if query_type in ("gene", "region"):
        return _result(
            "GENE_SCAN", None, signals,
            ["A gene or region has no single allele frequency, so no pooled "
             "transferability score is reported. See gene_scan for the "
             "per-variant comparison, and re-query individual rsIDs for a "
             "full live cross-reference."],
            None, None, None, None, None, None, None, india_sources, proxy_sources,
            global_basis=None, coverage=coverage, query=query, query_type=query_type,
        )

    # --- guard: was India asked at all? --------------------------------------
    if not coverage.get("india_queried"):
        return _result(
            "INSUFFICIENT_DATA", None, signals,
            ["No India-sampled resource answered. The frequency table below "
             "contains global and diaspora data only, so no statement about "
             "Indian representation can be made from this run."],
            india_maf, eur_maf, proxy_maf, global_maf,
            india_an, eur_an, proxy_an, india_sources, proxy_sources,
            global_basis=global_basis, coverage=coverage,
            query=query, query_type=query_type,
        )

    # --- no India frequency, though India was asked --------------------------
    if india_maf is None:
        if coverage.get("india_sources_ok"):
            evidence.append(
                "India-sampled resources returned records for this query but no "
                "usable cohort allele frequency, so no comparison is possible."
            )
            return _result("INSUFFICIENT_DATA", None, signals, evidence,
                           india_maf, eur_maf, proxy_maf, global_maf,
                           india_an, eur_an, proxy_an, india_sources, proxy_sources,
                           global_basis=global_basis, coverage=coverage,
                           query=query, query_type=query_type)

        absent_in = coverage.get("india_sources_absent") or []
        evidence.append(
            f"Queried and not found in: {', '.join(absent_in)}. "
            "A variant missing from India-sampled panels cannot carry a "
            "population-specific weight in any tool built on them."
        )
        if coverage.get("india_sources_failed"):
            evidence.append(
                "Note: " + ", ".join(coverage["india_sources_failed"]) +
                " could not be queried, so this absence is partial evidence only."
            )
        signals.append({
            "signal": "absent_from_indian_panels",
            "detail": f"absent from {len(absent_in)} India-sampled resource(s)",
            "weight": -45,
        })
        score: float = 30 if coverage.get("india_sources_failed") else 20
        return _result("ABSENT_FROM_INDIAN_PANELS", score, signals, evidence,
                       india_maf, eur_maf, proxy_maf, global_maf,
                       india_an, eur_an, proxy_an, india_sources, proxy_sources,
                       global_basis=global_basis, coverage=coverage,
                       query=query, query_type=query_type)

    # --- we have an India-sampled frequency ----------------------------------
    evidence.append(
        f"India-sampled MAF = {india_maf:.4f}"
        + (f" (allele number {india_an:,})" if india_an else "")
        + f", from {', '.join(india_sources)}."
    )
    score = 100.0

    # Signal 1 - divergence from the European default.
    log2fc = _fold_change(india_maf, eur_maf)
    if log2fc is not None:
        fc = 2 ** log2fc
        evidence.append(
            f"European-ancestry MAF = {eur_maf:.4f}; India/Europe fold change "
            f"= {fc:.2f}x (log2 = {log2fc:+.2f})."
        )
        if abs(log2fc) >= 1.5:
            signals.append({"signal": "strong_frequency_divergence",
                            "detail": f"{fc:.2f}x vs European ancestry",
                            "weight": -40})
            score -= 40
        elif abs(log2fc) >= 0.5:
            signals.append({"signal": "moderate_frequency_divergence",
                            "detail": f"{fc:.2f}x vs European ancestry",
                            "weight": -18})
            score -= 18
        else:
            signals.append({"signal": "frequencies_concordant",
                            "detail": f"{fc:.2f}x vs European ancestry",
                            "weight": 0})
    else:
        evidence.append("No European-ancestry frequency retrieved, so no "
                        "divergence could be computed.")
        score -= 10

    # Signal 2 - is the diaspora proxy actually a good stand-in?
    proxy_error = None
    if proxy_maf is not None and india_maf > 0:
        proxy_error = abs(proxy_maf - india_maf) / india_maf
        evidence.append(
            f"Diaspora South-Asian proxy MAF = {proxy_maf:.4f}, which differs "
            f"from the India-sampled value by {proxy_error * 100:.0f}%."
        )
        if proxy_error >= 0.5:
            signals.append({"signal": "diaspora_proxy_unreliable",
                            "detail": f"proxy off by {proxy_error * 100:.0f}%",
                            "weight": -15})
            score -= 15
        elif proxy_error >= 0.25:
            signals.append({"signal": "diaspora_proxy_approximate",
                            "detail": f"proxy off by {proxy_error * 100:.0f}%",
                            "weight": -7})
            score -= 7

    # Signal 3 - common in India, effectively invisible in European data.
    india_enriched = (
        india_maf >= RARE_MAF and eur_maf is not None and eur_maf < RARE_MAF / 10
    )
    if india_enriched:
        signals.append({"signal": "india_enriched",
                        "detail": f"MAF {india_maf:.4f} in India vs "
                                  f"{eur_maf:.5f} in European ancestry",
                        "weight": -35})
        score -= 35
        evidence.append(
            "This variant is polymorphic in India but essentially monomorphic "
            "in European-ancestry data, so European-derived tools carry no "
            "weight for it at all."
        )

    # Signal 4 - imputation plausibility. Rare in the reference panel means
    # poorly imputed in practice, regardless of divergence.
    if global_maf is not None and global_maf < RARE_MAF:
        signals.append({"signal": "rare_in_global_panels",
                        "detail": f"global MAF {global_maf:.5f} < {RARE_MAF}",
                        "weight": -15})
        score -= 15
        evidence.append(
            f"Global-panel MAF is {global_maf:.5f}. Variants this rare in the "
            "reference panel are imputed with low confidence."
        )

    # Signal 5 - cohort adequacy.
    if india_an is not None and india_an < MIN_TRUSTWORTHY_AN:
        signals.append({"signal": "small_indian_cohort",
                        "detail": f"allele number {india_an:,}",
                        "weight": -10})
        score -= 10
        evidence.append(
            f"The India-sampled allele number is only {india_an:,}; treat the "
            "frequency as provisional."
        )

    # Near 0.5, folding to MAF cannot tell which allele a source meant -- but
    # only for a source that did not say. Every resource still read here names
    # the allele behind each frequency, so the flag fires on an *unlabelled*
    # row near 0.5 rather than on any common variant. Raising it whenever some
    # population sits at 45% would mark the best-studied sites in the genome as
    # unreadable, which is a warning nobody can act on.
    ambiguous = any(f.af is not None and 0.4 < f.af < 0.6 and not f.allele
                    for f in india + eur + proxy)
    if ambiguous:
        evidence.append(
            "At least one frequency lies near 0.5, where folding to MAF cannot "
            "resolve which allele each source reported. Verify the allele "
            "direction manually before quoting the fold change."
        )

    score = max(0.0, min(100.0, score))

    if india_enriched:
        label = "INDIA_ENRICHED"
    elif log2fc is not None and abs(log2fc) >= 1.5:
        label = "POORLY_TRANSFERABLE"
    elif log2fc is not None and abs(log2fc) >= 0.5:
        label = "MODERATE_DIVERGENCE"
    elif score >= 75:
        label = "WELL_REPRESENTED"
    else:
        label = "MODERATE_DIVERGENCE"

    return _result(label, round(score, 1), signals, evidence,
                   india_maf, eur_maf, proxy_maf, global_maf,
                   india_an, eur_an, proxy_an, india_sources, proxy_sources,
                   log2fc=log2fc, proxy_error=proxy_error,
                   allele_direction_ambiguous=ambiguous,
                   global_basis=global_basis, coverage=coverage,
                   query=query, query_type=query_type)


def _result(label: str, score: float | None, signals: list[dict[str, Any]],
            evidence: list[str], india_maf: float | None, eur_maf: float | None,
            proxy_maf: float | None, global_maf: float | None,
            india_an: int | None, eur_an: int | None, proxy_an: int | None,
            india_sources: list[str], proxy_sources: list[str],
            *, log2fc: float | None = None, proxy_error: float | None = None,
            allele_direction_ambiguous: bool = False,
            global_basis: str | None = None,
            coverage: dict[str, Any] | None = None,
            query: str = "", query_type: str = "") -> dict[str, Any]:
    return {
        "query": query,
        "query_type": query_type,
        "label": label,
        "label_text": LABELS[label],
        "score": score,
        "score_meaning": "0-100; higher means global tools are more likely to "
                         "transfer to Indian populations for this query. "
                         "Heuristic over aggregate public data, not a clinical metric.",
        "frequencies_compared": {
            "india_sampled_maf": india_maf,
            "european_ancestry_maf": eur_maf,
            "diaspora_proxy_maf": proxy_maf,
            "global_maf": global_maf,
            "india_allele_number": india_an,
            "european_allele_number": eur_an,
            "proxy_allele_number": proxy_an,
            "global_maf_basis": global_basis,
        },
        "india_log2_fold_change_vs_european": (
            round(log2fc, 3) if log2fc is not None else None
        ),
        "diaspora_proxy_relative_error": (
            round(proxy_error, 3) if proxy_error is not None else None
        ),
        "allele_direction_ambiguous": allele_direction_ambiguous,
        "india_sources_used": india_sources,
        "proxy_sources_used": proxy_sources,
        "signals": signals,
        "evidence": evidence,
        "cohort_basis": cohort_basis(coverage or {}),
        "method": "MAF-folded comparison of India-sampled vs European-ancestry "
                  "allele frequencies across open aggregate resources.",
    }
