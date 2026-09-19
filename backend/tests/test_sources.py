"""Tests for the source adapters, with the network stubbed out.

The cases here are all real failures observed against the live services, not
hypotheticals: a PHP-backed source answering HTTP 200 with a stack trace,
gnomAD shedding load, Ensembl's batch endpoint skipping an unknown rsID, and a
local VCF that turns out to be the wrong file.
"""

from __future__ import annotations

import json

import pytest

from app.core import http as http_mod
from app.sources import ensembl, gnomad, indigen


class FakeResponse:
    def __init__(self, text, status=200, content_type="application/json"):
        self.text = text
        self.status_code = status
        self.headers = {"Content-Type": content_type}

    def json(self):
        return json.loads(self.text)


@pytest.fixture(autouse=True)
def no_cache(monkeypatch):
    monkeypatch.setattr("app.core.cache.get", lambda *a, **k: None)
    monkeypatch.setattr("app.core.cache.put", lambda *a, **k: None)


# --- Ensembl (1000 Genomes) ---------------------------------------------------

PHP_CRASH = (
    '<br />\n<b>Fatal error</b>:  Uncaught MongoDB\\Driver\\Exception\\'
    'ConnectionTimeoutException: No suitable servers found '
    "(`serverSelectionTryOnce` set): [connection refused calling hello on "
    "'localhost:27017']. Topology type: Single in /var/www/html/..."
)

#: One /overlap/id record, trimmed to the fields the adapter keeps.
OVERLAP_BODY = json.dumps([
    {"id": "rs1799853", "seq_region_name": "10", "start": 94942290,
     "end": 94942290, "alleles": ["C", "T"],
     "consequence_type": "missense_variant", "clinical_significance": []},
    {"id": "rs1057910", "seq_region_name": "10", "start": 94981296,
     "end": 94981296, "alleles": ["A", "C"],
     "consequence_type": "missense_variant", "clinical_significance": []},
])


def _pops(*rows):
    return [{"population": f"1000GENOMES:phase_3:{code}", "allele": allele,
             "frequency": af, "allele_count": ac}
            for code, allele, af, ac in rows]


def test_ensembl_gene_variations_lists_the_global_catalogue(monkeypatch):
    """A gene has no allele-frequency endpoint, so /overlap/id is what
    establishes that the global catalogue covers it at all."""
    monkeypatch.setattr(ensembl, "request",
                        lambda *a, **k: FakeResponse(OVERLAP_BODY))
    res = ensembl.gene_variations("ENSG00000138109", "CYP2C9")
    assert res.status == "ok"
    assert res.data["n_variants_in_ensembl"] == 2
    assert res.data["rsids"] == ["rs1799853", "rs1057910"]
    assert res.data["ensembl_gene_id"] == "ENSG00000138109"


def test_ensembl_gene_variations_empty_overlap_is_absence(monkeypatch):
    monkeypatch.setattr(ensembl, "request", lambda *a, **k: FakeResponse("[]"))
    res = ensembl.gene_variations("ENSG00000000000", "NOPE")
    assert res.status == "absent"
    assert res.is_evidence is True


def test_ensembl_gene_variations_unreachable_is_unavailable(monkeypatch):
    """An overlap call that did not answer must never read as "this gene has
    no variants in the global catalogue"."""
    monkeypatch.setattr(ensembl, "request", lambda *a, **k: None)
    res = ensembl.gene_variations("ENSG00000138109", "CYP2C9")
    assert res.status == "unavailable"
    assert res.is_evidence is False


def test_ensembl_gene_variations_rejects_a_crash_body(monkeypatch):
    monkeypatch.setattr(ensembl, "request",
                        lambda *a, **k: FakeResponse(PHP_CRASH))
    assert ensembl.gene_variations("ENSG1", "X").status == "unavailable"


def test_ensembl_batch_returns_frequencies_per_rsid(monkeypatch):
    body = json.dumps({
        "rs1799853": {"populations": _pops(("ALL", "T", 0.0479, 240),
                                           ("EUR", "T", 0.1243, 125),
                                           ("SAS", "T", 0.0348, 17))},
        "rs1057910": {"populations": _pops(("ALL", "C", 0.0485, 243))},
    })
    monkeypatch.setattr(ensembl, "request", lambda *a, **k: FakeResponse(body))
    out = ensembl.variants(["rs1799853", "rs1057910"])
    assert set(out) == {"rs1799853", "rs1057910"}
    eur = [f for f in out["rs1799853"] if f.population == "EUR"][0]
    assert eur.af == pytest.approx(0.1243)
    assert eur.scope == "global"
    sas = [f for f in out["rs1799853"] if f.population == "SAS"][0]
    assert sas.scope == "india_proxy", "1000G SAS is a diaspora proxy, not India"


def test_ensembl_batch_omits_an_rsid_ensembl_does_not_know(monkeypatch):
    """A gap in the batch response is unknown, not a frequency of zero."""
    body = json.dumps({"rs1799853": {"populations": _pops(("ALL", "T", 0.05, 1))}})
    monkeypatch.setattr(ensembl, "request", lambda *a, **k: FakeResponse(body))
    out = ensembl.variants(["rs1799853", "rs000000000"])
    assert "rs000000000" not in out


def test_ensembl_batch_survives_an_unreachable_endpoint(monkeypatch):
    monkeypatch.setattr(ensembl, "request", lambda *a, **k: None)
    assert ensembl.variants(["rs1799853"]) == {}


# --- gnomAD ------------------------------------------------------------------

def test_gnomad_service_overloaded_is_retried_then_unavailable(monkeypatch):
    body = json.dumps({"errors": [{"message": "Service overloaded"}], "data": None})
    calls = []

    def fake(*a, **k):
        calls.append(1)
        return FakeResponse(body)

    monkeypatch.setattr(gnomad, "request", fake)
    monkeypatch.setattr("time.sleep", lambda *_: None)
    res = gnomad.variant("rs1799853")
    assert res.status == "unavailable"
    assert len(calls) > 1, "a transient overload must be retried"


def test_gnomad_not_found_is_absence(monkeypatch):
    body = json.dumps({"errors": [{"message": "Variant not found"}], "data": None})
    monkeypatch.setattr(gnomad, "request", lambda *a, **k: FakeResponse(body))
    res = gnomad.variant("rs000000000")
    assert res.status == "absent"
    assert res.is_evidence is True


def test_gnomad_skips_sex_split_population_duplicates(monkeypatch):
    body = json.dumps({"data": {"variant": {
        "variant_id": "10-94942290-C-T", "chrom": "10", "pos": 94942290,
        "ref": "C", "alt": "T",
        "exome": {"ac": 171842, "an": 1461608, "populations": [
            {"id": "sas", "ac": 4230, "an": 86254},
            {"id": "sas_XX", "ac": 2000, "an": 40000},
            {"id": "nfe", "ac": 90000, "an": 700000},
        ]},
        "genome": None,
    }}})
    monkeypatch.setattr(gnomad, "request", lambda *a, **k: FakeResponse(body))
    res = gnomad.variant("rs1799853")
    assert res.status == "ok"
    assert {f.population for f in res.frequencies} == {"SAS", "NFE"}
    sas = [f for f in res.frequencies if f.population == "SAS"][0]
    assert sas.scope == "india_proxy"
    assert sas.sampled_in_india is False


# --- IndiGen -----------------------------------------------------------------

def test_indigen_reads_the_cohort_frequency_not_the_annotation(monkeypatch):
    """The record carries gnomAD_exome_SAS = 0.0468 alongside the cohort's own
    AC=63/AN=2050. Only the latter is India-sampled, and it is read from the
    counts: the INFO AF is rounded to 0.031."""
    body = json.dumps({"mydata": [{
        "Chr": "chr10", "Start": 94942290, "Ref": "C", "Alt": "T",
        "avsnp150": "rs1799853", "Gene_refGene": "CYP2C9",
        "Func_refGene": "exonic", "ExonicFunc_refGene": "nonsynonymous SNV",
        "gnomAD_exome_SAS": "0.0468", "gnomAD_exome_NFE": "0.128",
        "thousandg2015aug_eur": "0.1243",
        "Info": "AC=63;AF=0.031;AN=2050;DP=25988",
    }]})
    monkeypatch.setattr(indigen, "request", lambda *a, **k: FakeResponse(body))
    res = indigen.query("rs1799853")

    assert res.status == "ok"
    f = res.frequencies[0]
    assert f.af == pytest.approx(63 / 2050)  # cohort, not 0.0468
    assert f.an == 2050
    assert f.sampled_in_india is True

    v = res.data["variants"][0]
    assert v["af_india"] == pytest.approx(63 / 2050)
    assert v["af_european_annotated"] == pytest.approx(0.128)
    assert v["af_sas_proxy_annotated"] == pytest.approx(0.0468)


def test_indigen_empty_result_is_genuine_absence(monkeypatch):
    monkeypatch.setattr(indigen, "request",
                        lambda *a, **k: FakeResponse(json.dumps({"mydata": []})))
    res = indigen.query("rs000000000")
    assert res.status == "absent"
    assert res.is_evidence is True


def test_indigen_unreachable_is_unavailable(monkeypatch):
    monkeypatch.setattr(indigen, "request", lambda *a, **k: None)
    res = indigen.query("rs1799853")
    assert res.status == "unavailable"
    assert res.is_evidence is False


def test_indigen_annovar_dots_become_none(monkeypatch):
    body = json.dumps({"mydata": [{
        "Chr": "chr10", "Start": 1, "Ref": "C", "Alt": "T",
        "avsnp150": ".", "ExonicFunc_refGene": ".", "SIFT_pred": ".",
        "Info": "AF=0.01;AN=2050",
    }]})
    monkeypatch.setattr(indigen, "request", lambda *a, **k: FakeResponse(body))
    v = indigen.query("x").data["variants"][0]
    assert v["rsid"] is None and v["consequence"] is None and v["sift_pred"] is None


def test_wrong_local_vcf_is_unavailable_not_absent(monkeypatch, tmp_path):
    """The Alu-insertion subset has no SNPs at all, so a missing rsID in it is
    not evidence of anything."""
    vcf = tmp_path / "alu.vcf"
    vcf.write_text("##fileformat=VCFv4.2\n" + "".join(
        f"chr1\t{i}\t.\tA\tT\t.\t.\tAF=0.1\n" for i in range(1, 50)
    ), encoding="utf-8")

    monkeypatch.setattr(indigen, "_vcf_index", None)
    monkeypatch.setattr(indigen, "_vcf_index_size", 0)
    res = indigen.local_vcf("rs1799853", str(vcf))
    assert res.status == "unavailable"
    assert "Alu" in res.reason


def test_missing_local_vcf_is_unavailable(monkeypatch):
    monkeypatch.setattr(indigen, "_vcf_index", None)
    res = indigen.local_vcf("rs1799853", "C:/nope/missing.vcf")
    assert res.status == "unavailable"


# --- the JSON guard itself ---------------------------------------------------

@pytest.mark.parametrize("body", [
    PHP_CRASH,
    '"<br />\\n<b>Fatal error</b>: Uncaught ..."',
    "<!DOCTYPE html><html><body>nope</body></html>",
    "",
])
def test_json_body_rejects_non_json_regardless_of_header(body):
    assert http_mod.json_body(FakeResponse(body)) is None


def test_json_body_accepts_real_json():
    assert http_mod.json_body(FakeResponse('{"results": {}}')) == {"results": {}}


# --- circuit breaker ---------------------------------------------------------

def test_breaker_short_circuits_a_repeatedly_failing_source(monkeypatch):
    """A source that is down stays down for the session. Re-paying the full
    retry cost on every query is what turned a cold lookup into two minutes."""
    from app.core import breaker

    breaker.reset("indigen")
    calls = []

    def fake(*a, **k):
        calls.append(1)
        return FakeResponse(PHP_CRASH)

    monkeypatch.setattr(indigen, "request", fake)

    for _ in range(breaker.FAILURE_THRESHOLD):
        assert indigen.query("CYP2C9").status == "unavailable"
    before = len(calls)

    res = indigen.query("CYP2C9")
    assert res.status == "unavailable", "short-circuiting must still be unavailable"
    assert res.is_evidence is False, "and must never become evidence of absence"
    assert len(calls) == before, "the breaker should have skipped the network"
    assert "skipped" in res.reason

    breaker.reset("indigen")


def test_breaker_closes_again_after_a_good_answer(monkeypatch):
    """Two failures then a success must not leave the breaker one call from
    opening: a source that answered is healthy."""
    from app.core import breaker

    breaker.reset("indigen")
    monkeypatch.setattr(indigen, "request", lambda *a, **k: None)
    for _ in range(breaker.FAILURE_THRESHOLD - 1):
        indigen.query("CYP2C9")

    good = json.dumps({"mydata": [{
        "Chr": "chr10", "Start": 94942290, "Ref": "C", "Alt": "T",
        "Info": "AC=63;AF=0.031;AN=2050"}]})
    monkeypatch.setattr(indigen, "request", lambda *a, **k: FakeResponse(good))
    assert indigen.query("CYP2C9").status == "ok"

    monkeypatch.setattr(indigen, "request", lambda *a, **k: None)
    for _ in range(breaker.FAILURE_THRESHOLD - 1):
        indigen.query("CYP2C9")
    assert breaker.is_open("indigen") is False

    breaker.reset("indigen")


def test_breaker_recovers_after_cooldown(monkeypatch):
    import time as _time

    from app.core import breaker
    _real_now = _time.time()

    breaker.reset("indigen")
    for _ in range(breaker.FAILURE_THRESHOLD):
        breaker.record_failure("indigen", "down")
    assert breaker.is_open("indigen") is True

    # Jump past the cooldown instead of sleeping through it.
    import time as _time
    monkeypatch.setattr(_time, "time", lambda: _real_now + breaker.COOLDOWN_SECONDS + 1)
    assert breaker.is_open("indigen") is False, "one trial call must be let through"

    breaker.reset("indigen")


def test_gnomad_ambiguous_rsid_is_flagged_for_retry(monkeypatch):
    """A multi-allelic site returns several gnomAD variants for one rsID and
    gnomAD declines to guess. That is resolvable, not a dead source."""
    body = json.dumps({"errors": [{"message":
        "Multiple variants found, query using variant ID to select one."}],
        "data": None})
    monkeypatch.setattr(gnomad, "request", lambda *a, **k: FakeResponse(body))
    monkeypatch.setattr("time.sleep", lambda *_: None)
    res = gnomad.variant("rs1057910")
    assert res.status == "unavailable"
    assert res.data.get("ambiguous_rsid") is True


def test_gnomad_variant_id_query_uses_the_right_argument(monkeypatch):
    """gnomAD's schema spells it variantId; variant_id is rejected outright."""
    seen = {}

    def fake(method, url, **kw):
        seen["query"] = kw["json"]["query"]
        seen["variables"] = kw["json"]["variables"]
        return FakeResponse(json.dumps({"data": {"variant": {
            "variant_id": "10-94981296-A-C", "chrom": "10", "pos": 94981296,
            "ref": "A", "alt": "C", "genome": None,
            "exome": {"ac": 100, "an": 1000,
                      "populations": [{"id": "sas", "ac": 50, "an": 500}]},
        }}}))

    monkeypatch.setattr(gnomad, "request", fake)
    res = gnomad.variant("rs1057910", variant_id="10-94981296-A-C")
    assert res.status == "ok"
    assert "variantId:" in seen["query"]
    assert "variant_id:" not in seen["query"]
    assert seen["variables"]["variantId"] == "10-94981296-A-C"


def test_indigen_keeps_the_rounded_af_when_counts_are_missing(monkeypatch):
    body = json.dumps({"mydata": [{
        "Chr": "chr10", "Start": 1, "Ref": "C", "Alt": "T",
        "Info": "AF=0.031;DP=25988",
    }]})
    monkeypatch.setattr(indigen, "request", lambda *a, **k: FakeResponse(body))
    assert indigen.query("rs1").frequencies[0].af == pytest.approx(0.031)
