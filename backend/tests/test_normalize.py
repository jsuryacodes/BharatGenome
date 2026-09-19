"""Normalisation: the contract is that a rewrite is recorded and a failure is
never silently downgraded into a different kind of query."""

from __future__ import annotations

import pytest

from app import normalize as nm
from app.sources import mygene, recoder
from app.sources.base import unavailable

# --- syntactic classification, no network ------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("rs1799853", "rsid"),
    ("RS1799853", "rsid"),
    ("rs 1799853", "rsid"),
    ("chr10:94938000-94942500", "region"),
    ("10:94938000-94942500", "region"),
    ("chr10:94,938,000-94,942,500", "region"),
    ("10-94942290-C-T", "vcf"),
    ("chr10:94942290:C:T", "vcf"),
    ("NM_000769.4:c.430C>T", "hgvs"),
    ("NC_000010.11:g.94942290C>T", "hgvs"),
    ("NP_000760.3:p.Arg144Cys", "hgvs"),
    ("NC_000010.11:94942289:C:T", "spdi"),
    ("CYP2C9", "gene"),
    ("1799853", "bare_dbsnp"),
])
def test_classify(raw, expected):
    assert nm.classify(raw) == expected


def test_region_needs_no_network(monkeypatch):
    """A region is pure syntax. It must not depend on an upstream being up."""
    def explode(*a, **kw):
        raise AssertionError("a region query must not call an external source")

    monkeypatch.setattr(recoder, "recode", explode)
    monkeypatch.setattr(mygene, "query_gene", explode)

    nq = nm.normalize("10:94,938,000-94942500")
    assert nq.kind == "region"
    assert nq.canonical == "chr10:94938000-94942500"
    assert nq.chrom == "10" and nq.start == 94938000 and nq.end == 94942500
    assert any("normalised" in note for note in nq.notes)


def test_reversed_region_is_swapped_and_reported():
    nq = nm.normalize("chr10:94942500-94938000")
    assert (nq.start, nq.end) == (94938000, 94942500)
    assert any("reversed" in n for n in nq.notes)


# --- failure is reported as failure, never as a different answer --------------

def test_unresolvable_variant_is_not_downgraded_to_a_gene(monkeypatch):
    """The central rule: a recoder outage must not turn an rsID into a gene
    symbol, because the gene lookup would then come back 'not found' and read
    as evidence that the variant does not exist."""
    monkeypatch.setattr(
        recoder, "recode",
        lambda term: ([], "Ensembl Variant Recoder unreachable", []))

    nq = nm.normalize("rs1799853")
    assert nq.kind == "rsid"            # still a variant query
    assert nq.canonical == "rs1799853"  # passed through unchanged
    assert any("not evidence" in n for n in nq.notes)


def test_a_recoder_outage_still_leaves_the_rsid_usable(monkeypatch):
    """Ensembl and IndiGen both take an rsID directly, so an outage in the
    *recoder* must cost the coordinates and nothing else. Dropping the
    identifier made both sources report 'not applicable' and returned an empty
    result for a variant that is in every database."""
    monkeypatch.setattr(
        recoder, "recode",
        lambda term: ([], "Ensembl Variant Recoder unreachable", []))

    nq = nm.normalize("rs1799853")
    assert nq.rsid == "rs1799853"
    # the identifier itself resolved; only the enrichment failed
    assert nq.status == "ok"
    assert nq.pos is None and nq.ref is None
    assert any("only the coordinates" in n for n in nq.notes)


def test_an_unparseable_variant_is_still_reported_as_unresolved(monkeypatch):
    """Nothing usable came back, and that must not be dressed up as success."""
    monkeypatch.setattr(
        recoder, "recode",
        lambda term: ([], "Ensembl Variant Recoder unreachable", []))

    nq = nm.normalize("10-94942290-C-T")
    assert nq.rsid is None
    assert nq.status == "unresolved"


def test_mygene_outage_keeps_the_symbol_as_typed(monkeypatch):
    monkeypatch.setattr(
        mygene, "query_gene",
        lambda term: unavailable(mygene.SOURCE, "MyGene.info unreachable"))
    monkeypatch.setattr(recoder, "recode", lambda term: ([], "not a variant", []))

    nq = nm.normalize("CYP2C9")
    assert nq.kind == "gene"
    assert nq.status == "unresolved"
    assert nq.canonical == "CYP2C9"
    assert any("could not be reached" in n or "matched no human gene" in n
               for n in nq.notes)


# --- allele pinning ----------------------------------------------------------

def _multiallelic() -> nm.NormalizedQuery:
    nq = nm.NormalizedQuery(raw="rs1799853", kind="rsid", canonical="rs1799853")
    nq.ref, nq.alt = "C", "A"
    nq.hgvsp = ["ENSP00000260682.6:p.Arg144Ser"]
    nq.alternate_alleles = [
        {"allele": "A", "ref": "C", "alt": "A", "chrom": "10", "pos": 94942290,
         "hgvsp": ["ENSP00000260682.6:p.Arg144Ser"], "hgvsg": [], "hgvsc": [],
         "spdi": [], "vcf_string": ["10-94942290-C-A"]},
        {"allele": "T", "ref": "C", "alt": "T", "chrom": "10", "pos": 94942290,
         "hgvsp": ["ENSP00000260682.6:p.Arg144Cys"], "hgvsg": [], "hgvsc": [],
         "spdi": [], "vcf_string": ["10-94942290-C-T"]},
    ]
    return nq


def test_prefer_allele_repins_and_says_so():
    nq = _multiallelic()
    assert nq.prefer_allele("T") is True
    assert nq.alt == "T"
    assert nq.hgvsp == ["ENSP00000260682.6:p.Arg144Cys"]
    assert nq.vcf_string == "10-94942290-C-T"
    assert any("Pinned to the ALT allele 'T'" in n for n in nq.notes)


def test_prefer_allele_ignores_an_allele_the_variant_does_not_have():
    nq = _multiallelic()
    assert nq.prefer_allele("G") is False
    assert nq.alt == "A"


def test_prefer_allele_is_a_no_op_when_already_selected():
    nq = _multiallelic()
    assert nq.prefer_allele("A") is False
    assert nq.notes == []


def test_ambiguity_note_does_not_claim_an_allele():
    """The pre-source note must not assert which allele the figures describe --
    that is decided later, and a stale claim contradicts the pinning note."""
    alleles = [
        recoder.RecodedAllele("A", {"id": ["rs1799853"], "spdi": []}),
        recoder.RecodedAllele("T", {"id": ["rs1799853"], "spdi": []}),
    ]
    nq = nm.NormalizedQuery(raw="rs1799853", kind="rsid", canonical="rs1799853")
    nm._apply_recoded(nq, alleles)
    assert nq.status == "ambiguous"
    assert len(nq.notes) == 1
    assert "Frequencies below are for" not in nq.notes[0]
