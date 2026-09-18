"""Tests for the reasoning layer.

These are the tests that matter scientifically: they pin down the cases where
the tool must refuse to draw a conclusion. A regression here does not crash
anything -- it silently prints a false claim about Indian populations.
"""

from __future__ import annotations

import pytest

from app.analysis import coverage as coverage_mod
from app.analysis import gene_scan, transferability
from app.sources.base import (Frequency, absent, not_applicable, ok,
                              unavailable)


def freq(pop, af, *, scope="global", india=False, source="test", an=None):
    return Frequency(source=source, population=pop, label=pop, allele="T",
                     af=af, scope=scope, sampled_in_india=india, an=an)


# --- the central rule: a broken source is not evidence of absence ------------

def test_unavailable_india_source_is_not_absence():
    sources = {
        "genomeindia": unavailable("GI-DB", "database down"),
        "indigen": unavailable("IndiGen", "unreachable"),
        "1000genomes": ok("1000G", frequencies=[freq("EUR", 0.12)]),
    }
    cov = coverage_mod.summarise(sources)

    assert cov["india_queried"] is False
    assert "INSUFFICIENT DATA" in cov["verdict"]
    assert "POSSIBLE GAP" not in cov["verdict"]

    result = transferability.assess([freq("EUR", 0.12)], cov,
                                    query="rs1", query_type="rsid")
    assert result["label"] == "INSUFFICIENT_DATA"
    assert result["score"] is None


def test_genuine_absence_is_reported_as_a_gap():
    sources = {
        "indigen": absent("IndiGen", "not in catalogue"),
        "1000genomes": ok("1000G", frequencies=[freq("EUR", 0.12)]),
    }
    cov = coverage_mod.summarise(sources)
    assert cov["india_queried"] is True
    assert "POSSIBLE GAP" in cov["verdict"]

    result = transferability.assess([freq("EUR", 0.12)], cov,
                                    query="rs1", query_type="rsid")
    assert result["label"] == "ABSENT_FROM_INDIAN_PANELS"


def test_partial_failure_is_flagged_in_the_evidence():
    sources = {
        "indigen": absent("IndiGen", "not in catalogue"),
        "genomeindia": unavailable("GI-DB", "database down"),
        "1000genomes": ok("1000G", frequencies=[freq("EUR", 0.12)]),
    }
    cov = coverage_mod.summarise(sources)
    result = transferability.assess([freq("EUR", 0.12)], cov,
                                    query="rs1", query_type="rsid")
    assert result["label"] == "ABSENT_FROM_INDIAN_PANELS"
    assert any("partial evidence" in e for e in result["evidence"])


def test_not_applicable_is_not_counted_as_a_failure():
    sources = {
        "indigen": ok("IndiGen", frequencies=[
            freq("IND", 0.03, scope="india", india=True, an=2050)]),
        "gnomad": not_applicable("gnomAD", "no gene-level endpoint"),
    }
    cov = coverage_mod.summarise(sources)
    assert "gnomad" in cov["sources_not_applicable"]
    assert "gnomad" not in cov["sources_failed"]


# --- the arithmetic ----------------------------------------------------------

def test_divergent_variant_is_called_poorly_transferable():
    freqs = [
        freq("IND", 0.031, scope="india", india=True, source="IndiGen", an=2050),
        freq("EUR", 0.1243, source="1000G"),
        freq("SAS", 0.0348, scope="india_proxy", source="1000G"),
        freq("ALL", 0.0479, source="1000G"),
    ]
    cov = coverage_mod.summarise({"indigen": ok("IndiGen", frequencies=freqs)})
    res = transferability.assess(freqs, cov, query="rs1799853", query_type="rsid")

    assert res["label"] == "POORLY_TRANSFERABLE"
    assert res["india_log2_fold_change_vs_european"] < -1.5
    # the diaspora proxy overstates the Indian frequency by more than 10%
    assert res["diaspora_proxy_relative_error"] > 0.1


def test_concordant_variant_is_called_well_represented():
    freqs = [
        freq("IND", 0.30, scope="india", india=True, an=2050),
        freq("EUR", 0.32),
        freq("SAS", 0.31, scope="india_proxy"),
        freq("ALL", 0.31),
    ]
    cov = coverage_mod.summarise({"indigen": ok("IndiGen", frequencies=freqs)})
    res = transferability.assess(freqs, cov, query="rsX", query_type="rsid")
    assert res["label"] == "WELL_REPRESENTED"
    assert res["score"] >= 75


def test_india_enriched_variant_is_flagged():
    freqs = [
        freq("IND", 0.05, scope="india", india=True, an=2050),
        freq("EUR", 0.00002),
    ]
    cov = coverage_mod.summarise({"indigen": ok("IndiGen", frequencies=freqs)})
    res = transferability.assess(freqs, cov, query="rsY", query_type="rsid")
    assert res["label"] == "INDIA_ENRICHED"


def test_maf_folding_removes_a_false_divergence():
    """One source reporting ALT (0.95) and another MAF (0.05) is a bookkeeping
    difference, not a 19-fold population divergence."""
    freqs = [
        freq("IND", 0.95, scope="india", india=True, an=2050),  # ALT-coded
        freq("EUR", 0.05),                                       # MAF-coded
    ]
    cov = coverage_mod.summarise({"indigen": ok("IndiGen", frequencies=freqs)})
    res = transferability.assess(freqs, cov, query="rsZ", query_type="rsid")
    assert abs(res["india_log2_fold_change_vs_european"]) < 0.1
    assert res["label"] == "WELL_REPRESENTED"


def test_near_half_frequencies_raise_the_ambiguity_flag():
    freqs = [
        freq("IND", 0.48, scope="india", india=True, an=2050),
        freq("EUR", 0.45),
    ]
    cov = coverage_mod.summarise({"indigen": ok("IndiGen", frequencies=freqs)})
    res = transferability.assess(freqs, cov, query="rsW", query_type="rsid")
    assert res["allele_direction_ambiguous"] is True


def test_small_cohort_lowers_the_score():
    small = [freq("IND", 0.03, scope="india", india=True, an=100),
             freq("EUR", 0.032)]
    big = [freq("IND", 0.03, scope="india", india=True, an=9000),
           freq("EUR", 0.032)]
    cov_s = coverage_mod.summarise({"indigen": ok("IndiGen", frequencies=small)})
    cov_b = coverage_mod.summarise({"indigen": ok("IndiGen", frequencies=big)})
    r_s = transferability.assess(small, cov_s, query="a", query_type="rsid")
    r_b = transferability.assess(big, cov_b, query="a", query_type="rsid")
    assert r_s["score"] < r_b["score"]


# --- gene queries must not be scored as if they were one variant ------------

def test_gene_query_returns_a_scan_not_a_pooled_score():
    freqs = [freq("IND", 0.03, scope="india", india=True, an=2050),
             freq("IND", 0.40, scope="india", india=True, an=2050)]
    cov = coverage_mod.summarise({"indigen": ok("IndiGen", frequencies=freqs)})
    res = transferability.assess(freqs, cov, query="CYP2C9", query_type="gene")
    assert res["label"] == "GENE_SCAN"
    assert res["score"] is None
    assert res["frequencies_compared"]["india_sampled_maf"] is None


def test_gene_scan_ranks_divergent_variants_and_refuses_fake_ratios():
    variants = [
        {"chrom": "chr10", "pos": 1, "af_india": 0.05,
         "af_european_annotated": 0.0, "consequence": "nonsynonymous SNV"},
        {"chrom": "chr10", "pos": 2, "af_india": 0.20,
         "af_european_annotated": 0.21, "consequence": None},
        {"chrom": "chr10", "pos": 3, "af_india": 0.10,
         "af_european_annotated": 0.01, "consequence": None},
    ]
    res = gene_scan.scan(variants, gene="TEST")

    assert res["n_with_india_frequency"] == 3
    # the zero-frequency European comparison yields no fold change at all
    zero = [v for v in res["top_divergent"] if v["pos"] == 1][0]
    assert zero["fold_change_vs_european"] is None
    assert "not observed" in zero["european_status"]
    # the concordant variant ranks last
    assert res["top_divergent"][-1]["pos"] == 2


# --- naming what the numbers actually rest on -------------------------------

def test_cohort_basis_names_the_cohort_actually_used():
    cov = coverage_mod.summarise({
        "indigen": ok("IndiGen", frequencies=[
            freq("IND", 0.031, scope="india", india=True, an=2050)]),
        "genomeindia": unavailable("GI-DB", "database down"),
    })
    basis = transferability.cohort_basis(cov)
    assert "IndiGen" in basis and "1,029" in basis
    assert "GenomeIndia" in basis and "could not be queried" in basis
    # the reader is told the size of what is missing, not just that it is missing
    assert "10,797" in basis


def test_cohort_basis_when_everything_answered():
    cov = coverage_mod.summarise({
        "indigen": ok("IndiGen", frequencies=[
            freq("IND", 0.031, scope="india", india=True, an=2050)]),
        "genomeindia": ok("GI-DB", frequencies=[
            freq("IND", 0.028, scope="india", india=True, an=19536)]),
    })
    basis = transferability.cohort_basis(cov)
    assert "could not be queried" not in basis
    assert "IndiGen" in basis and "GenomeIndia" in basis


def test_cohort_basis_when_nothing_answered():
    cov = coverage_mod.summarise({
        "indigen": unavailable("IndiGen", "unreachable"),
        "genomeindia": unavailable("GI-DB", "database down"),
    })
    assert "No India-sampled resource could be queried" in \
        transferability.cohort_basis(cov)


def test_cohort_basis_rides_along_on_every_assessment():
    freqs = [freq("IND", 0.031, scope="india", india=True, an=2050),
             freq("EUR", 0.1243)]
    cov = coverage_mod.summarise({
        "indigen": ok("IndiGen", frequencies=freqs),
        "genomeindia": unavailable("GI-DB", "down"),
    })
    res = transferability.assess(freqs, cov, query="rs1", query_type="rsid")
    assert "IndiGen" in res["cohort_basis"]
