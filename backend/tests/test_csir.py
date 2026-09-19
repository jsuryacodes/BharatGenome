"""The CSIR mobile-element callset.

The frequencies here are computed rather than read, so the arithmetic is worth
pinning down -- and so is the rule that an Alu callset asked about an SNV
answers `n/a` and never `absent`.
"""

from __future__ import annotations

import textwrap

import pytest

from app.sources import csir

# Two samples' worth of header plus three insertions, with deliberately awkward
# genotypes: a no-call, a phased call, and a site nobody carries.
VCF = textwrap.dedent("""\
    ##fileformat=VCFv4.2
    ##ALT=<ID=INS:ME:ALU,Description="Insertion of element">
    #CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tIND1\tIND2\tIND3\tIND4
    1\t1000\tALU_1\tC\t<INS:ME:ALU>\t.\tPASS\tSVTYPE=ALU;SVLEN=281;MEINFO=AluYa5,0,281,+;INTERNAL=NM_001130045,INTRONIC;TSD=AAAG\tGT\t0/1\t1/1\t0/0\t./.
    1\t2000\tALU_2\tA\t<INS:ME:ALU>\t.\trSD\tSVTYPE=ALU;SVLEN=267;MEINFO=AluJo,13,280,-;INTERNAL=null,null;TSD=null\tGT\t0|1\t0/0\t0/0\t0/0
    2\t5000\tALU_3\tT\t<INS:ME:ALU>\t.\tPASS\tSVTYPE=ALU;MEINFO=AluYb8,0,300,+;INTERNAL=null,null\tGT\t0/0\t0/0\t0/0\t0/0
    """)


@pytest.fixture
def callset(tmp_path, monkeypatch):
    """A tiny callset, with the module's process-wide index state reset."""
    path = tmp_path / "mini.vcf"
    path.write_text(VCF, encoding="utf-8")
    monkeypatch.setattr(csir, "CSIR_VCF_PATH", str(path))
    monkeypatch.setattr(csir, "CSIR_INDEX_PATH", tmp_path / "index.json")
    monkeypatch.setattr(csir, "_index", None)
    monkeypatch.setattr(csir, "_load_error", None)
    return path


def test_frequency_is_computed_from_genotypes(callset):
    result = csir.by_region("1", 900, 1100)
    assert result.status == "ok"
    variant = result.data["variants"][0]
    # 0/1 + 1/1 + 0/0 = 3 ALT alleles over 3 called samples = 6 alleles.
    # The ./. sample contributes nothing to either count.
    assert (variant["ac"], variant["an"]) == (3, 6)
    assert variant["af"] == pytest.approx(0.5)
    assert variant["n_hom_alt"] == 1
    assert variant["n_no_call"] == 1


def test_no_call_lowers_an_rather_than_counting_as_reference(callset):
    """Reading ./. as 0/0 would give AN=8 and AF=0.375 -- a frequency deflated
    by missingness, which for a low-coverage MEI callset is not a rounding
    error."""
    variant = csir.by_region("1", 900, 1100).data["variants"][0]
    assert variant["an"] == 6
    assert variant["af"] != pytest.approx(3 / 8)


def test_phased_genotypes_are_counted(callset):
    variant = csir.by_region("1", 1900, 2100).data["variants"][0]
    assert (variant["ac"], variant["an"]) == (1, 8)


def test_annotation_is_parsed(callset):
    variant = csir.by_region("1", 900, 1100).data["variants"][0]
    assert variant["me_family"] == "AluYa5"
    assert variant["sv_length"] == 281
    assert variant["refseq_accession"] == "NM_001130045"
    assert variant["genic_context"] == "INTRONIC"
    assert variant["target_site_duplication"] == "AAAG"


def test_null_annotations_become_none(callset):
    """ANNOVAR-style 'null' left as-is reads as real content in a report."""
    variant = csir.by_region("1", 1900, 2100).data["variants"][0]
    assert variant["refseq_accession"] is None
    assert variant["target_site_duplication"] is None


def test_monomorphic_site_keeps_its_zero(callset):
    """AF 0 over a real AN is an observation -- genotyped, nobody carries it --
    and is kept as such. It is not the same thing as a missing frequency."""
    result = csir.by_region("2", 4900, 5100)
    assert result.status == "ok"
    assert result.data["variants"][0]["af"] == 0
    assert result.frequencies[0].af == 0
    assert result.frequencies[0].an == 8


def test_neighbouring_insertions_are_not_pooled_into_the_comparison(callset):
    """A nearby Alu insertion is a different variant. If its frequency reached
    the comparison table it would stand in for the queried SNV's Indian
    frequency, which is the exact substitution this service exists to prevent."""
    result = csir.for_variant("1", 1000 + 10)
    assert result.status == "ok"
    assert result.data["count"] == 1          # the insertion is still reported
    assert result.frequencies == []           # but contributes no frequency row
    assert result.data["neighbouring_insertions_not_pooled"] is True


def test_snv_query_is_not_applicable_not_absent(callset):
    """The rule this module exists to honour: a callset that structurally
    cannot hold SNVs must never contribute an India-sampled 'absent'."""
    result = csir.for_variant("1", 500_000)
    assert result.status == "n/a"
    assert "cannot hold an SNV" in (result.reason or "")


def test_a_neighbouring_insertion_is_reported(callset):
    result = csir.for_variant("1", 1000 + 10)
    assert result.status == "ok"
    assert "not the queried variant itself" in (result.caveat or "")


def test_empty_window_is_absent_and_scoped_to_alu(callset):
    result = csir.by_region("1", 900_000, 901_000)
    assert result.status == "absent"
    assert "mobile elements only" in (result.reason or "")


def test_missing_file_is_unavailable_not_absent(tmp_path, monkeypatch):
    monkeypatch.setattr(csir, "CSIR_VCF_PATH", str(tmp_path / "nope.vcf"))
    monkeypatch.setattr(csir, "_index", None)
    monkeypatch.setattr(csir, "_load_error", None)
    assert csir.by_region("1", 1, 2).status == "unavailable"


def test_index_is_rebuilt_when_the_vcf_changes(callset, tmp_path, monkeypatch):
    """A stale index served against a replaced VCF would report the old
    cohort's frequencies under the new file's name."""
    assert csir.by_region("1", 900, 1100).data["count"] == 1
    index_path = tmp_path / "index.json"
    assert index_path.exists()

    callset.write_text(
        VCF.replace("1\t1000\tALU_1", "1\t1000\tALU_1_EDITED"), encoding="utf-8")
    monkeypatch.setattr(csir, "_index", None)

    variant = csir.by_region("1", 900, 1100).data["variants"][0]
    assert variant["id"] == "ALU_1_EDITED"


def test_summary_counts_common_insertions(callset):
    summary = csir.summary()
    assert summary["available"] is True
    assert summary["n_variants"] == 3
    assert summary["n_samples"] == 4
    assert summary["n_common_in_india"] == 2   # AF 0.5 and 0.125; the 0.0 is out
