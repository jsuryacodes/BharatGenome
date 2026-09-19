"""The live 1000 Genomes cross-reference that gives a gene its global column.

A gene has no allele-frequency endpoint anywhere, which is why it used to
report ``n/a`` on the global side and leave the Explore page saying
"Comparable: No" for every gene ever queried. It is answered in two calls
instead: ``/overlap/id/{ENSEMBL_GENE_ID}?feature=variation`` says which
variants the global catalogue holds inside the gene, and the batch form of
``/variation/human/{rsid}?pops=1`` says how common the ranked ones are.

What is pinned here is the part that could quietly go wrong: an unobserved
allele must read as zero only when the population's own rows account for the
whole cohort, and a variant the batch did not answer for must stay unknown
rather than being rounded down to a frequency nobody measured.
"""

from __future__ import annotations

import pytest

from app import service
from app.sources.base import Frequency, SourceResult, ok


def freq(pop, allele, af, scope="global"):
    return Frequency(source="1000G", population=pop, label=pop, allele=allele,
                     af=af, scope=scope, sampled_in_india=False)


# --- reading one allele out of a population's rows ---------------------------

def test_allele_frequency_reads_the_matching_allele():
    rows = [freq("EUR", "G", 0.88), freq("EUR", "A", 0.12)]
    assert service._allele_frequency(rows, "EUR", "A") == pytest.approx(0.12)


def test_unobserved_allele_is_zero_only_when_the_cohort_is_accounted_for():
    """Ensembl lists only the alleles a population carries. When those already
    sum to the whole cohort, the ALT was observed zero times -- a measurement.
    Anything less and the answer is unknown."""
    complete = [freq("EAS", "G", 1.0)]
    assert service._allele_frequency(complete, "EAS", "A") == 0.0

    partial = [freq("EAS", "G", 0.6)]
    assert service._allele_frequency(partial, "EAS", "A") is None


def test_a_population_with_no_rows_is_unknown():
    assert service._allele_frequency([freq("EUR", "A", 0.12)], "SAS", "A") is None


# --- attaching the live figures to a scan ------------------------------------

def _scan(rows):
    return {"top_divergent": rows, "protein_altering_divergent": [],
            "india_enriched": [], "lead_variant": rows[0] if rows else None}


def _overlap(*rsids) -> SourceResult:
    return ok("1000 Genomes (Ensembl)",
              data={"ensembl_gene_id": "ENSG1", "rsids": list(rsids)})


def test_cross_reference_writes_live_frequencies_onto_the_ranked_rows(monkeypatch):
    row = {"rsid": "rs1801133", "alt": "A", "af_india": 0.1449,
           "af_european_annotated": 0.3397}
    monkeypatch.setattr(service.ensembl, "variants", lambda ids: {
        "rs1801133": [freq("ALL", "A", 0.245), freq("EUR", "A", 0.24),
                      freq("SAS", "A", 0.16, scope="india_proxy")]})

    stats = service._cross_reference_gene(_scan([row]), _overlap("rs1801133"))

    assert stats == {"n_cross_referenced": 1, "n_requested": 1}
    assert row["af_1000g_all"] == pytest.approx(0.245)
    assert row["af_1000g_eur"] == pytest.approx(0.24)
    assert row["af_1000g_sas"] == pytest.approx(0.16)
    assert row["cross_referenced_1000g"] is True
    # The annotation is kept alongside, never overwritten.
    assert row["af_european_annotated"] == pytest.approx(0.3397)


def test_a_variant_the_batch_did_not_answer_stays_unknown(monkeypatch):
    row = {"rsid": "rs999", "alt": "A", "af_india": 0.1,
           "af_european_annotated": 0.3}
    monkeypatch.setattr(service.ensembl, "variants", lambda ids: {})

    stats = service._cross_reference_gene(_scan([row]), _overlap("rs999"))

    assert stats["n_cross_referenced"] == 0
    assert row["cross_referenced_1000g"] is False
    assert "af_1000g_eur" not in row, "a gap must never become a frequency"


def test_only_variants_ensembl_places_in_the_gene_are_requested(monkeypatch):
    """The overlap catalogue and the frequencies must describe one locus."""
    asked: list[list[str]] = []

    def capture(ids):
        asked.append(list(ids))
        return {}

    monkeypatch.setattr(service.ensembl, "variants", capture)
    rows = [{"rsid": "rs1", "alt": "A", "af_india": 0.1},
            {"rsid": "rs_elsewhere", "alt": "T", "af_india": 0.2}]
    service._cross_reference_gene(_scan(rows), _overlap("rs1"))

    assert asked == [["rs1"]]


def test_a_stale_diaspora_warning_is_recomputed_from_the_live_figure(monkeypatch):
    """The annotated SAS column can disagree wildly with the live one. The
    warning must follow the live figure, not the column it contradicts."""
    row = {"rsid": "rs2260946", "alt": "C", "af_india": 0.267,
           "af_european_annotated": 0.0696,
           "diaspora_check": "India-sampled 26.7% vs South Asian diaspora "
                             "2.3%, verify before relying on it"}
    monkeypatch.setattr(service.ensembl, "variants", lambda ids: {
        "rs2260946": [freq("EUR", "C", 0.0696),
                      freq("SAS", "C", 0.154, scope="india_proxy")]})

    service._cross_reference_gene(_scan([row]), _overlap("rs2260946"))

    assert "diaspora_check" not in row, (
        "the live SAS figure agrees closely enough to withdraw the warning")


def test_a_real_disagreement_with_the_live_figure_still_warns(monkeypatch):
    row = {"rsid": "rs1", "alt": "C", "af_india": 0.40}
    monkeypatch.setattr(service.ensembl, "variants", lambda ids: {
        "rs1": [freq("SAS", "C", 0.05, scope="india_proxy")]})

    service._cross_reference_gene(_scan([row]), _overlap("rs1"))

    assert "1000 Genomes SAS" in row["diaspora_check"]


def test_a_row_without_an_rsid_is_skipped(monkeypatch):
    monkeypatch.setattr(service.ensembl, "variants",
                        lambda ids: pytest.fail("nothing to ask for"))
    row = {"rsid": None, "alt": "A", "af_india": 0.1}
    assert service._cross_reference_gene(_scan([row]), _overlap()) == {
        "n_cross_referenced": 0, "n_requested": 0}
