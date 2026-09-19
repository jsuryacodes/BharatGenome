"""API-shape tests. The network is stubbed at the service boundary."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import service
from app.main import app

client = TestClient(app)

SAMPLE = {
    "query": "rs1799853",
    "query_type": "rsid",
    "timestamp": "2026-09-18T12:00:00",
    "assembly": "GRCh38 / hg38 across all sources (no liftover applied)",
    "safety": "RESEARCH AID ONLY.",
    "gene_symbol": "CYP2C9",
    "position": {"chrom": "10", "pos": 94942290},
    "sources": {"indigen": {"source": "IndiGen", "status": "ok",
                            "reason": None, "caveat": None, "frequencies": []}},
    "frequencies": [{
        "source": "IndiGen", "population": "IND", "label": "IndiGen",
        "allele": "T", "af": 0.031, "ac": 63, "an": 2050,
        "scope": "india", "sampled_in_india": True,
    }],
    "coverage": {
        "verdict": "COMPARABLE", "india_queried": True,
        "india_sources_ok": ["indigen"], "india_sources_absent": [],
        "india_sources_failed": [], "global_sources_ok": ["1000genomes"],
        "global_sources_absent": [], "sources_failed": [],
        "sources_not_applicable": [], "status_detail": {"indigen": "ok"},
        "failure_notice": None,
    },
    "assessment": {
        "query": "rs1799853", "query_type": "rsid",
        "label": "POORLY_TRANSFERABLE", "label_text": "Strong divergence",
        "score": 45.0, "score_meaning": "0-100",
        "frequencies_compared": {"india_sampled_maf": 0.031},
        "india_log2_fold_change_vs_european": -2.08,
        "diaspora_proxy_relative_error": 0.56,
        "allele_direction_ambiguous": False,
        "india_sources_used": ["IndiGen"], "proxy_sources_used": ["1000G"],
        "signals": [], "evidence": ["..."], "method": "MAF-folded comparison",
    },
    "elapsed_seconds": 1.2,
}


def test_root_lists_endpoints():
    """The machine-readable index moved to /api when / became the search UI."""
    r = client.get("/api")
    assert r.status_code == 200
    assert "/api/lookup?q=rs1799853" in r.json()["endpoints"]


def test_lookup_returns_the_documented_shape(monkeypatch):
    monkeypatch.setattr("app.api.routes.service.lookup", lambda *a, **k: SAMPLE)
    r = client.get("/api/lookup", params={"q": "rs1799853"})
    assert r.status_code == 200
    body = r.json()
    assert body["assessment"]["label"] == "POORLY_TRANSFERABLE"
    assert body["coverage"]["india_queried"] is True
    assert body["frequencies"][0]["sampled_in_india"] is True


def test_lookup_rejects_an_empty_query():
    assert client.get("/api/lookup", params={"q": "a"}).status_code == 422


def test_health_reports_per_source_state(monkeypatch):
    monkeypatch.setattr("app.api.routes.service.health", lambda: {
        "checks": [{"key": "1000genomes", "source": "Ensembl REST", "up": False},
                   {"key": "indigen", "source": "IndiGen", "up": True}],
        "all_up": False, "india_sources_up": True,
        "note": "down sources are 'unavailable', never 'absent'",
        "warning": None, "safety": "RESEARCH AID ONLY.",
    })
    body = client.get("/api/health").json()
    assert body["all_up"] is False
    assert body["india_sources_up"] is True
    # Clients join health to COHORTS on `key`; the label carries failure text.
    assert [c["key"] for c in body["checks"]] == ["1000genomes", "indigen"]


def test_cohorts_exposes_the_sampling_caveats():
    body = client.get("/api/cohorts").json()
    assert body["cohorts"]["1000genomes"]["sampled_in_india"] is False
    assert body["cohorts"]["indigen"]["sampled_in_india"] is True
    assert "diaspora" in body["cohorts"]["1000genomes"]["description"].lower()


def test_source_exception_becomes_a_500_not_a_crash(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("upstream exploded")
    monkeypatch.setattr("app.api.routes.service.lookup", boom)
    r = client.get("/api/lookup", params={"q": "rs1799853"})
    assert r.status_code == 500
    assert "upstream exploded" in r.json()["detail"]


# --- the search UI -----------------------------------------------------------

def test_root_serves_the_search_page():
    r = client.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    body = r.text
    assert "<title>BharatGenome" in body
    assert 'id="q"' in body and 'id="out"' in body
    assert "/api/lookup?q=" in body, "the page must call the real API"


def test_api_index_still_lists_endpoints():
    body = client.get("/api").json()
    assert body["ui"] == "/"
    assert "/api/lookup?q=rs1799853" in body["endpoints"]


def test_gene_scan_survives_the_response_model():
    """Undeclared fields are dropped by the response model. gene_scan is the
    entire answer to a gene query, so losing it empties the UI table."""
    payload = dict(SAMPLE)
    payload["query"] = "CYP2C9"
    payload["query_type"] = "gene"
    payload["gene_scan"] = {
        "gene": "CYP2C9",
        "n_variants_in_catalogue": 3950,
        "n_with_india_frequency": 3950,
        "n_comparable_to_european": 33,
        "n_india_enriched": 46,
        "top_divergent": [{"chrom": "chr10", "pos": 94942663,
                           "rsid": "rs548546464", "maf_india": 0.058,
                           "india_enriched": True}],
        "india_enriched": [],
        "protein_altering_divergent": [],
        "thresholds": {"min_maf_for_comparison": 0.005},
        "caveat": "annotations, not live values",
    }

    import app.api.routes as routes
    original = routes.service.lookup
    routes.service.lookup = lambda *a, **k: payload
    try:
        body = client.get("/api/lookup", params={"q": "CYP2C9"}).json()
    finally:
        routes.service.lookup = original

    assert body.get("gene_scan"), "gene_scan must not be stripped"
    assert body["gene_scan"]["n_india_enriched"] == 46
    assert body["gene_scan"]["top_divergent"][0]["rsid"] == "rs548546464"


def test_health_keys_match_the_cohort_keys(monkeypatch):
    """The frontend joins /api/health to /api/cohorts on `key`.

    If a probe key drifts from its COHORTS key, the methodology table silently
    shows every source as "not checked" rather than failing loudly, so the
    invariant is pinned here instead of being left to integration.
    """
    from app import service
    from app.config import COHORTS

    # Keep this offline: the probes make live requests otherwise.
    monkeypatch.setattr(
        service, "_HEALTH_PROBES",
        tuple((key, lambda: (True, "stub")) for key, _ in service._HEALTH_PROBES),
    )
    keys = {c["key"] for c in service.health()["checks"]}

    # PubMed, the Variant Recoder and MyGene are services, not cohorts: they
    # contribute no genomes and carry no COHORTS entry by design. Everything
    # else must have one. Adding a probe therefore forces an explicit decision
    # about which of the two it is, rather than silently failing this join.
    assert keys - service.NON_COHORT_HEALTH_KEYS == set(COHORTS)
    assert service._INDIA_KEYS <= keys
    assert all(COHORTS[k]["sampled_in_india"] for k in service._INDIA_KEYS)


# --- POST /api/analyze: the contract the Next.js Explore page renders --------
LEAD = {"rsid": "rs1801133", "chrom": "chr1", "pos": 11796321, "ref": "G",
        "alt": "A", "region": "exonic", "consequence": "nonsynonymous SNV",
        "aa_change": "MTHFR:NM_005957:exon5:c.C665T:p.A222V",
        "clinvar": "drug response", "af_india": 297 / 2050, "ac_india": 297,
        "an_india": 2050, "af_european_annotated": 0.3397,
        "maf_india": 0.1449, "maf_european_annotated": 0.3397,
        "fold_change_vs_european": 0.43, "divergence": 0.1948,
        "abs_difference": 0.1948, "notable": True, "protein_altering": True}
INTRONIC = {"rsid": "rs3818762", "chrom": "chr1", "pos": 11800000, "ref": "G",
            "alt": "C", "region": "intronic", "af_india": 0.43,
            "af_european_annotated": 0.2, "fold_change_vs_european": 2.15,
            "divergence": 0.23, "linked_variants": ["rs1", "rs2"]}
GENE_SAMPLE = {
    **SAMPLE,
    "query": "MTHFR",
    "query_type": "gene",
    "gene_symbol": "MTHFR",
    "normalized": {"raw": "MTHFR", "kind": "gene", "canonical": "MTHFR",
                   "status": "ok", "gene_symbol": "MTHFR", "chrom": "1",
                   "start": 11785723, "end": 11806455, "notes": []},
    "sources": {
        "indigen": {"source": "IndiGen (CSIR-IGIB)", "status": "ok",
                    "frequencies": [], "variants_total": 402},
        "indigen_vcf": {"source": "IndiGenomes local VCF",
                        "status": "unavailable",
                        "reason": "no local VCF configured",
                        "frequencies": []},
        "gnomad": {"source": "gnomAD v4", "status": "n/a",
                   "reason": "no gene-level endpoint", "frequencies": []},
    },
    "coverage": {**SAMPLE["coverage"], "global_sources_ok": [],
                 "india_sources_failed": ["indigen_vcf"],
                 "sources_failed": ["indigen_vcf"]},
    "assessment": {**SAMPLE["assessment"], "label": "GENE_SCAN",
                   "label_text": "Gene query", "score": None,
                   "frequencies_compared": {}},
    "gene_scan": {
        "gene": "MTHFR", "n_variants_in_catalogue": 402, "n_outside_gene": 40,
        "n_with_india_frequency": 402, "n_comparable_to_european": 101,
        "n_ranked": 90, "n_india_enriched": 5, "lead_basis": "annotated",
        "caveat": "Annotated European frequencies.",
        "protein_altering_divergent": [LEAD],
        "india_enriched": [],
        # A wider but anonymous gap, which must still sort above the lead.
        "top_divergent": [INTRONIC, LEAD],
    },
    "lead_variant": {**LEAD, "sources": {
        "1000genomes": {
            "source": "1000 Genomes (Ensembl)", "status": "ok", "frequencies": [
                {"source": "1000G", "population": "ALL", "label": "ALL",
                 "allele": "A", "af": 0.2454, "scope": "global"},
                {"source": "1000G", "population": "ALL", "label": "ALL",
                 "allele": "G", "af": 0.7546, "scope": "global"},
                # The ALT is absent from this population's rows: frequency 0.
                {"source": "1000G", "population": "EUR", "label": "EUR",
                 "allele": "G", "af": 1.0, "scope": "global"},
            ]},
        "gnomad": {
            "source": "gnomAD v4", "status": "ok", "alt": "A",
            "totals": {"exome": {"ac": 300, "an": 1000},
                       "genome": {"ac": 20, "an": 100}},
            "frequencies": [
                {"source": "gnomAD-exome", "population": "SAS",
                 "label": "South Asian", "allele": "A", "ac": 14, "an": 100},
                {"source": "gnomAD-genome", "population": "SAS",
                 "label": "South Asian", "allele": "A", "ac": 1, "an": 10},
                {"source": "gnomAD-exome", "population": "NFE",
                 "label": "Non-Finnish European", "allele": "A", "ac": 34,
                 "an": 100},
            ]},
    }},
}


def test_analyze_translates_a_variant_lookup(monkeypatch):
    sample = {**SAMPLE, "assessment": {
        **SAMPLE["assessment"],
        "frequencies_compared": {"india_sampled_maf": 0.031,
                                 "european_ancestry_maf": 0.12,
                                 "global_maf": 0.05}}}
    monkeypatch.setattr("app.api.analyze.service.lookup", lambda *a, **k: sample)
    r = client.post("/api/analyze", json={"query": "rs1799853", "kind": "auto"})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"query", "identity", "indian_population_data",
                         "global_population_data", "comparison", "allele_profile",
                         "evidence", "literature", "provenance", "limitations"}
    deltas = {d["allele"]: d for d in body["comparison"]["allele_frequency_deltas"]}
    assert deltas["MAF · European ancestry"]["direction"] == "higher_in_global"
    # Nothing to compare against is reported as such, never as a zero.
    assert deltas["MAF · South Asian diaspora"]["direction"] == "unknown"


def test_analyze_gene_keeps_an_unavailable_source_visible(monkeypatch):
    monkeypatch.setattr("app.api.analyze.service.lookup", lambda *a, **k: GENE_SAMPLE)
    body = client.post("/api/analyze", json={"query": "MTHFR"}).json()
    indian = body["indian_population_data"]
    assert indian[0]["provider_id"] == "indigen" and indian[0]["status"] == "ok"
    vcf = next(e for e in indian if e["provider_id"] == "indigen_vcf")
    assert vcf["status"] == "error", "a down source must never read as no_data"
    rows = body["comparison"]["allele_frequency_deltas"]
    # The lead is in both scan lists, and shown once.
    assert [r["allele"] for r in rows] == ["rs3818762 G>C", "rs1801133 G>A"]


def test_analyze_gene_rows_are_sorted_and_described(monkeypatch):
    monkeypatch.setattr("app.api.analyze.service.lookup", lambda *a, **k: GENE_SAMPLE)
    body = client.post("/api/analyze", json={"query": "MTHFR"}).json()
    comparison = body["comparison"]
    rows = comparison["allele_frequency_deltas"]
    gaps = [r["absolute_difference"] for r in rows]
    assert gaps == sorted(gaps, reverse=True)
    assert comparison["reference_label"] == "European"
    lead = rows[1]
    assert lead["direction"] == "higher_in_global"
    assert "p.A222V" in lead["note"] and "ClinVar: drug response" in lead["note"]
    assert "+2 variants" in rows[0]["note"]


def test_analyze_gene_fills_identity_from_the_lead_variant(monkeypatch):
    monkeypatch.setattr("app.api.analyze.service.lookup", lambda *a, **k: GENE_SAMPLE)
    body = client.post("/api/analyze", json={"query": "MTHFR"}).json()
    identity = body["identity"]
    assert identity["end"] == 11806455
    assert identity["variant_count"] == 362  # the intergenic flank excluded
    lead = identity["lead_variant"]
    assert lead["rsid"] == "rs1801133"
    assert (lead["reference_allele"], lead["alternate_allele"]) == ("G", "A")
    assert "90 variants" in lead["reason"]
    # The Indian card shows the lead's real count, not an empty bar...
    freq = body["indian_population_data"][0]["frequencies"][0]
    assert freq["allele"] == "A"
    assert (freq["allele_count"], freq["allele_number"]) == (297, 2050)
    # ...and the global card the lead variant as fetched live.
    glob = body["global_population_data"][0]
    assert glob["population_label"] == "All 1000 Genomes samples"
    assert "Lead variant rs1801133" in glob["message"]


def test_analyze_allele_profile_reads_every_population(monkeypatch):
    monkeypatch.setattr("app.api.analyze.service.lookup", lambda *a, **k: GENE_SAMPLE)
    body = client.post("/api/analyze", json={"query": "MTHFR"}).json()
    profile = body["allele_profile"]
    assert profile["allele"] == "A"
    rows = {r["population"]: r for r in profile["rows"]}
    assert rows["IndiGen (CSIR)"]["allele_count"] == 297
    # gnomAD exomes and genomes are summed, as the gnomAD browser does.
    assert rows["gnomAD, all samples"]["allele_number"] == 1100
    assert rows["gnomAD, all samples"]["frequency"] == pytest.approx(320 / 1100)
    assert rows["South Asian (gnomAD)"]["frequency"] == pytest.approx(15 / 110)
    assert rows["1000 Genomes, all samples"]["frequency"] == pytest.approx(0.2454)
    # gnomAD supplied continental groups, so 1000G's are not repeated.
    assert "European (1000 Genomes)" not in rows
    order = ["india", "diaspora", "global", "continental"]
    groups = [r["group"] for r in profile["rows"]]
    assert groups == sorted(groups, key=order.index)


def test_thousand_genomes_alt_absent_from_a_population_reads_as_zero():
    from app.api.analyze import _thousand_genomes_rows

    src = GENE_SAMPLE["lead_variant"]["sources"]["1000genomes"]
    rows = {r.population: r
            for r in _thousand_genomes_rows(src, "A", continental=True)}
    assert rows["European (1000 Genomes)"].frequency == 0.0


def test_similar_needs_both_alleles_close():
    """88.9% vs 93.7% is 0.95x on the ALT, but 1.76x on the other allele."""
    from app.api.analyze import _delta

    assert _delta("x", 0.889, 0.937).direction == "higher_in_global"
    assert _delta("x", 0.50, 0.52).direction == "similar"


def test_analyze_reports_a_pipeline_failure_as_502(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("upstream exploded")

    monkeypatch.setattr("app.api.analyze.service.lookup", boom)
    r = client.post("/api/analyze", json={"query": "MTHFR"})
    assert r.status_code == 502
    assert "upstream exploded" in r.json()["detail"]


# --- the population-context panel: who each column is actually about ---------

def test_population_context_names_the_indian_and_global_populations(monkeypatch):
    """The panel used to be three yes/no cells, which said that evidence
    existed without ever saying for whom. Every population behind either
    column must be named, and a diaspora cohort must be labelled as one."""
    sample = {**SAMPLE, "normalized": {**SAMPLE.get("normalized", {}),
                                       "raw": "rs1799853", "kind": "rsid",
                                       "canonical": "rs1799853", "status": "ok",
                                       "chrom": "10", "pos": 94942290,
                                       "ref": "C", "alt": "T", "notes": []}}
    sample["sources"] = {
        "indigen": {"source": "IndiGen (CSIR-IGIB)", "status": "ok",
                    "frequencies": [{"source": "IndiGen", "population": "IND",
                                     "label": "IndiGen", "allele": "T",
                                     "af": 0.031, "ac": 63, "an": 2050,
                                     "scope": "india",
                                     "sampled_in_india": True}]},
        "1000genomes": {
            "source": "1000 Genomes (Ensembl)", "status": "ok", "frequencies": [
                {"source": "1000G", "population": "ALL", "label": "ALL",
                 "allele": "T", "af": 0.0479, "scope": "global"},
                {"source": "1000G", "population": "SAS", "label": "SAS",
                 "allele": "T", "af": 0.0348, "scope": "india_proxy"},
                {"source": "1000G", "population": "EUR", "label": "EUR",
                 "allele": "T", "af": 0.1243, "scope": "global"},
            ]},
    }
    monkeypatch.setattr("app.api.analyze.service.lookup", lambda *a, **k: sample)
    coverage = client.post("/api/analyze",
                           json={"query": "rs1799853"}).json()["comparison"]["coverage"]

    india = {p["label"]: p for p in coverage["indian_populations"]}
    assert india, "the Indian column must name the cohort behind it"
    assert all(p["sampled_in_india"] for p in india.values())
    assert india["IndiGen (CSIR)"]["frequency"] == pytest.approx(0.031)

    world = {p["label"]: p for p in coverage["global_populations"]}
    assert "1000 Genomes, all samples" in world
    assert "European (1000 Genomes)" in world
    diaspora = world["South Asian diaspora (1000 Genomes)"]
    assert diaspora["scope"] == "diaspora"
    assert diaspora["sampled_in_india"] is False, (
        "1000G SAS is sampled in Houston, Lahore, Dhaka and the UK")


def test_population_context_is_comparable_when_both_sides_answered(monkeypatch):
    sample = {**SAMPLE, "assessment": {
        **SAMPLE["assessment"],
        "frequencies_compared": {"india_sampled_maf": 0.031,
                                 "european_ancestry_maf": 0.1243,
                                 "global_maf": 0.0479,
                                 "india_allele_number": 2050}}}
    monkeypatch.setattr("app.api.analyze.service.lookup", lambda *a, **k: sample)
    coverage = client.post("/api/analyze",
                           json={"query": "rs1799853"}).json()["comparison"]["coverage"]
    assert coverage["indian_data_available"] is True
    assert coverage["global_data_available"] is True
    assert coverage["comparable"] is True


# --- research confidence -----------------------------------------------------

def test_variant_confidence_is_high_when_both_sides_are_well_covered(monkeypatch):
    sample = {**SAMPLE, "assessment": {
        **SAMPLE["assessment"],
        "frequencies_compared": {"india_sampled_maf": 0.031,
                                 "european_ancestry_maf": 0.1243,
                                 "global_maf": 0.0479,
                                 "india_allele_number": 2050}}}
    monkeypatch.setattr("app.api.analyze.service.lookup", lambda *a, **k: sample)
    body = client.post("/api/analyze", json={"query": "rs1799853"}).json()
    assert body["comparison"]["evidence_assessment"]["confidence"] == "high"


def test_variant_confidence_falls_back_when_the_cohort_is_small(monkeypatch):
    sample = {**SAMPLE, "assessment": {
        **SAMPLE["assessment"],
        "frequencies_compared": {"india_sampled_maf": 0.031,
                                 "european_ancestry_maf": 0.1243,
                                 "india_allele_number": 120}}}
    monkeypatch.setattr("app.api.analyze.service.lookup", lambda *a, **k: sample)
    body = client.post("/api/analyze", json={"query": "rs1799853"}).json()
    assert body["comparison"]["evidence_assessment"]["confidence"] == "low"


def test_gene_confidence_rises_with_a_live_cross_reference(monkeypatch):
    """A gene used to be pinned at "low" whatever the run achieved. Now that
    the ranked rows are fetched live from 1000 Genomes, a well-covered gene
    must be able to reach "high"."""
    from app.api.analyze import _gene_confidence

    coverage = {"india_queried": True, "global_sources_ok": ["1000genomes"]}
    rich = {"n_ranked": 90, "live_cross_reference": {"n_cross_referenced": 30}}
    assert _gene_confidence(rich, coverage) == "high"

    thin = {"n_ranked": 4, "live_cross_reference": {"n_cross_referenced": 2}}
    assert _gene_confidence(thin, coverage) == "moderate"

    no_global = {"india_queried": True, "global_sources_ok": []}
    assert _gene_confidence(rich, no_global) == "low"

    assert _gene_confidence(rich, {"india_queried": False}) == "unknown"
    assert _gene_confidence({}, coverage) == "unknown"


def test_gene_confidence_is_read_from_the_scan_end_to_end(monkeypatch):
    sample = {**GENE_SAMPLE}
    sample["coverage"] = {**GENE_SAMPLE["coverage"],
                          "global_sources_ok": ["1000genomes"]}
    sample["gene_scan"] = {**GENE_SAMPLE["gene_scan"],
                           "live_cross_reference": {"n_cross_referenced": 12,
                                                    "n_requested": 12}}
    monkeypatch.setattr("app.api.analyze.service.lookup", lambda *a, **k: sample)
    body = client.post("/api/analyze", json={"query": "MTHFR"}).json()
    assert body["comparison"]["evidence_assessment"]["confidence"] == "high"


# --- a gene's European column, fetched live ----------------------------------

def test_gene_rows_prefer_the_live_1000_genomes_frequency(monkeypatch):
    """Where a row carries a live figure it must be used, and the ratio
    recomputed from it -- not left on the static ANNOVAR annotation."""
    lead = {**LEAD, "af_1000g_eur": 0.24, "af_1000g_sas": 0.16,
            "cross_referenced_1000g": True}
    sample = {**GENE_SAMPLE, "gene_scan": {
        **GENE_SAMPLE["gene_scan"],
        "protein_altering_divergent": [lead],
        "top_divergent": [lead]}}
    monkeypatch.setattr("app.api.analyze.service.lookup", lambda *a, **k: sample)
    rows = client.post("/api/analyze",
                       json={"query": "MTHFR"}).json()["comparison"][
                           "allele_frequency_deltas"]
    row = next(r for r in rows if r["allele"] == "rs1801133 G>A")
    assert row["global_frequency"] == pytest.approx(0.24), "live, not 0.3397"
    assert row["fold_change"] == pytest.approx((297 / 2050) / 0.24)
    assert "1000G EUR live" in row["note"]
    assert "SAS diaspora 16.0%" in row["note"]


def test_gene_rows_keep_the_annotation_when_nothing_was_fetched(monkeypatch):
    monkeypatch.setattr("app.api.analyze.service.lookup", lambda *a, **k: GENE_SAMPLE)
    rows = client.post("/api/analyze",
                       json={"query": "MTHFR"}).json()["comparison"][
                           "allele_frequency_deltas"]
    row = next(r for r in rows if r["allele"] == "rs1801133 G>A")
    assert row["global_frequency"] == pytest.approx(0.3397)
    assert "1000G EUR live" not in (row["note"] or "")

# --- GET /api/analyze/stream: the Explore page's progress bar ----------------
def _sse(text: str) -> list[tuple[str, dict]]:
    """Parse an SSE body into (event name, payload) pairs."""
    import json

    out = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        out.append((lines["event"], json.loads(lines["data"])))
    return out


def test_analyze_stream_reports_every_step_then_the_result(monkeypatch):
    def lookup(*a, on_progress=None, **k):
        for done, label in enumerate(["Query resolved as a gene",
                                      "IndiGen (CSIR-IGIB) answered",
                                      "Literature searched"], start=1):
            on_progress({"label": label, "done": done, "total": 3})
        return GENE_SAMPLE

    monkeypatch.setattr("app.api.analyze.service.lookup", lookup)
    r = client.get("/api/analyze/stream", params={"query": "MTHFR"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")

    events = _sse(r.text)
    assert [name for name, _ in events] == ["progress"] * 3 + ["result"]
    # The bar is driven straight off these: monotonic, and never over 100%.
    steps = [payload for name, payload in events if name == "progress"]
    assert [s["done"] for s in steps] == [1, 2, 3]
    assert all(s["done"] <= s["total"] for s in steps)
    assert steps[1]["label"] == "IndiGen (CSIR-IGIB) answered"
    assert events[-1][1]["identity"]["gene_symbol"] == "MTHFR"


def test_analyze_stream_reports_a_pipeline_failure_without_closing_as_ok(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("upstream exploded")

    monkeypatch.setattr("app.api.analyze.service.lookup", boom)
    events = _sse(client.get("/api/analyze/stream", params={"query": "MTHFR"}).text)
    # Named `failed`, not `error`: EventSource reserves `error` for the
    # transport, and the page retries only the transport case.
    assert events == [("failed", {"detail": "RuntimeError: upstream exploded"})]


def test_every_source_step_has_a_label_to_report():
    assert set(service._SOURCE_STEPS) == {"rsid", "variant", "gene", "region"}
    for kind, keys in service._SOURCE_STEPS.items():
        assert keys, kind
        assert set(keys) <= set(service.SOURCE_LABELS), kind


@pytest.mark.parametrize("query", ["MTHFR", "rs1801133"])
def test_the_step_total_matches_the_steps_the_pipeline_really_runs(monkeypatch, query):
    """The bar must finish full, on every query kind.

    `lookup` declares its step total up front and then counts steps off as it
    completes them, and the two are written thirty lines apart. A step added to
    the pipeline without a matching term in the total leaves the bar stranded
    short of 100%, or jumps the denominator mid-run -- which is exactly what a
    progress bar is not allowed to do. This runs the real pipeline with the
    network stubbed out and holds the two to each other.
    """
    # An unreachable source trips its circuit breaker, and that state is global
    # to the process. Give this run its own, so a later test does not inherit a
    # source this one knocked out.
    monkeypatch.setattr("app.core.breaker._state", {})
    for source in ("mygene", "indigen", "pubmed", "gnomad", "recoder",
                   "ensembl"):
        monkeypatch.setattr(f"app.sources.{source}.request", lambda *a, **k: None)

    seen: list[dict] = []
    service.lookup(query, on_progress=seen.append)

    assert seen, "the pipeline reported no progress at all"
    assert [e["done"] for e in seen] == list(range(1, len(seen) + 1))
    assert {e["total"] for e in seen} == {len(seen)}, "the total moved mid-run"
    assert all(e["label"] for e in seen)


def test_progress_is_a_noop_without_a_sink():
    p = service.Progress()
    p.step("counted but not reported")
    assert p.done == 1


def test_progress_never_reports_more_than_complete():
    seen = []
    p = service.Progress(seen.append)
    p.total = 1
    p.step("one")
    p.step("a step the total did not know about")
    assert [e["done"] <= e["total"] for e in seen] == [True, True]
