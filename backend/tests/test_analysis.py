"""Tests for the reasoning layer.

These are the tests that matter scientifically: they pin down the cases where
the tool must refuse to draw a conclusion. A regression here does not crash
anything -- it silently prints a false claim about Indian populations.
"""

from __future__ import annotations

import pytest

from app.analysis import coverage as coverage_mod
from app.analysis import gene_scan, transferability
from app.sources.base import Frequency, absent, not_applicable, ok, unavailable


def freq(pop, af, *, scope="global", india=False, source="test", an=None):
    return Frequency(source=source, population=pop, label=pop, allele="T",
                     af=af, scope=scope, sampled_in_india=india, an=an)


# --- the central rule: a broken source is not evidence of absence ------------

def test_unavailable_india_source_is_not_absence():
    sources = {
        "indigen": unavailable("IndiGen", "unreachable"),
        "indigen_vcf": unavailable("IndiGenomes local VCF", "not configured"),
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
        "indigen_vcf": unavailable("IndiGenomes local VCF", "unreadable"),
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


def test_an_unlabelled_frequency_near_half_raises_the_ambiguity_flag():
    """Folding to MAF loses the allele direction only where the source never
    stated it. A row near 0.5 with no allele is exactly that case."""
    freqs = [
        freq("IND", 0.48, scope="india", india=True, an=2050),
        freq("EUR", 0.45),
    ]
    for f in freqs:
        f.allele = None
    cov = coverage_mod.summarise({"indigen": ok("IndiGen", frequencies=freqs)})
    res = transferability.assess(freqs, cov, query="rsW", query_type="rsid")
    assert res["allele_direction_ambiguous"] is True


def test_a_labelled_frequency_near_half_does_not_raise_it():
    """Every source still read here names the allele behind each frequency, so
    a common variant must not be flagged as unreadable just for being common."""
    freqs = [
        freq("IND", 0.48, scope="india", india=True, an=2050),
        freq("EUR", 0.45),
    ]
    assert all(f.allele for f in freqs)
    cov = coverage_mod.summarise({"indigen": ok("IndiGen", frequencies=freqs)})
    res = transferability.assess(freqs, cov, query="rsW", query_type="rsid")
    assert res["allele_direction_ambiguous"] is False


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


def gv(pos, india, eur, **kw):
    """A gene-scan input record, IndiGen-shaped."""
    return {"chrom": "chr10", "pos": pos, "ref": "G", "alt": "A",
            "rsid": f"rs{pos}", "region": "intronic", "af_india": india,
            "af_european_annotated": eur, **kw}


def test_gene_scan_ranks_by_absolute_gap_not_by_ratio():
    """0.6% vs 0.02% is a 30x ratio off a handful of alleles; CYP2C19*2's 37%
    vs 15% is 2.5x and is the finding. The ranking must put the second first."""
    res = gene_scan.scan([gv(1, 0.006, 0.0002), gv(2, 0.37, 0.15)])
    assert [v["pos"] for v in res["top_divergent"]] == [2, 1]
    assert res["top_divergent"][0]["abs_difference"] == pytest.approx(0.22)


def test_gene_scan_compares_the_same_allele_without_folding():
    """Folding 0.6 and 0.4 to MAF gives 0.4 and 0.4 -- a 20-point gap erased."""
    res = gene_scan.scan([gv(1, 0.6, 0.4)])
    assert res["top_divergent"][0]["abs_difference"] == pytest.approx(0.2)


def test_gene_scan_does_not_rank_the_intergenic_flank():
    res = gene_scan.scan([gv(1, 0.5, 0.1, region="intergenic"), gv(2, 0.3, 0.2)])
    assert [v["pos"] for v in res["top_divergent"]] == [2]
    assert res["n_outside_gene"] == 1
    assert res["n_variants_in_catalogue"] == 2


def test_gene_scan_reports_a_haplotype_once():
    res = gene_scan.scan([gv(1, 0.48, 0.20), gv(2, 0.485, 0.21), gv(3, 0.479, 0.205),
                          gv(4, 0.30, 0.10)])
    rows = res["top_divergent"]
    assert len(rows) == 2
    assert len(rows[0]["linked_variants"]) == 2


def test_gene_scan_never_merges_rare_variants():
    """Two 1% variants agreeing is coincidence, not linkage."""
    res = gene_scan.scan([gv(1, 0.010, 0.0), gv(2, 0.011, 0.0)])
    assert len(res["top_divergent"]) == 2


def test_gene_scan_lead_is_an_annotated_snv():
    res = gene_scan.scan([
        gv(1, 0.48, 0.20),                                   # wider, anonymous
        gv(2, 0.37, 0.15, region="exonic", clinvar_sig="drug_response"),
        gv(3, 0.60, 0.10, ref="GAAT", alt="-", region="exonic"),  # indel
    ])
    assert res["lead_variant"]["pos"] == 2
    assert res["lead_basis"] == "annotated"


def test_gene_scan_benign_clinvar_does_not_make_a_lead():
    res = gene_scan.scan([gv(1, 0.48, 0.20),
                          gv(2, 0.37, 0.15, clinvar_sig="Benign")])
    assert res["lead_variant"]["pos"] == 1
    assert res["lead_basis"] == "overall"


def test_gene_scan_flags_an_india_vs_diaspora_disagreement():
    """IndiGen 26.7% where gnomAD's South Asians sit at 2.3% is likelier an
    artefact than biology: shown with the disagreement stated, never the lead."""
    res = gene_scan.scan([gv(1, 0.267, 0.0155, af_sas_proxy_annotated=0.0231),
                          gv(2, 0.37, 0.15, af_sas_proxy_annotated=0.32)])
    flagged = next(v for v in res["top_divergent"] if v["pos"] == 1)
    assert "26.7%" in flagged["diaspora_check"]
    assert res["lead_variant"]["pos"] == 2


def test_gene_scan_india_enriched_is_sorted_by_india_frequency():
    res = gene_scan.scan([gv(1, 0.012, 0.0), gv(2, 0.07, 0.0), gv(3, 0.03, None)])
    assert [v["pos"] for v in res["india_enriched"]] == [2, 3, 1]


def test_notable_reads_both_alleles_near_fixation():
    """99.5% vs 98% is a 1.5-point gap and 1.02x on the common allele, but the
    other allele is 0.5% vs 2% -- fourfold."""
    res = gene_scan.scan([gv(1, 0.995, 0.98, consequence="nonsynonymous SNV")])
    assert res["top_divergent"][0]["notable"] is True
    assert res["protein_altering_divergent"]


# --- naming what the numbers actually rest on -------------------------------

def test_cohort_basis_names_the_cohort_actually_used():
    cov = coverage_mod.summarise({
        "indigen": ok("IndiGen", frequencies=[
            freq("IND", 0.031, scope="india", india=True, an=2050)]),
    })
    basis = transferability.cohort_basis(cov)
    # the reader is told the size of what the figure rests on, not just its name
    assert "IndiGen" in basis and "1,029" in basis
    assert "could not be queried" not in basis


def test_cohort_basis_names_what_is_missing_and_how_large_it_was():
    cov = coverage_mod.summarise({
        "indigen": unavailable("IndiGen", "unreachable"),
        "indigen_vcf": ok("IndiGenomes local VCF", frequencies=[
            freq("IND", 0.031, scope="india", india=True, an=2050)]),
    })
    basis = transferability.cohort_basis(cov)
    assert "could not be queried" in basis
    assert "IndiGen" in basis


def test_cohort_basis_when_nothing_answered():
    cov = coverage_mod.summarise({
        "indigen": unavailable("IndiGen", "unreachable"),
        "indigen_vcf": unavailable("IndiGenomes local VCF", "not configured"),
    })
    assert "No India-sampled resource could be queried" in \
        transferability.cohort_basis(cov)


def test_cohort_basis_rides_along_on_every_assessment():
    freqs = [freq("IND", 0.031, scope="india", india=True, an=2050),
             freq("EUR", 0.1243)]
    cov = coverage_mod.summarise({
        "indigen": ok("IndiGen", frequencies=freqs),
    })
    res = transferability.assess(freqs, cov, query="rs1", query_type="rsid")
    assert "IndiGen" in res["cohort_basis"]
