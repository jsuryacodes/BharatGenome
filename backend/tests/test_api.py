"""API-shape tests. The network is stubbed at the service boundary."""

from __future__ import annotations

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
        "checks": [{"key": "genomeindia", "source": "GI-DB", "up": False},
                   {"key": "indigen", "source": "IndiGen", "up": True}],
        "all_up": False, "india_sources_up": True,
        "note": "down sources are 'unavailable', never 'absent'",
        "warning": None, "safety": "RESEARCH AID ONLY.",
    })
    body = client.get("/api/health").json()
    assert body["all_up"] is False
    assert body["india_sources_up"] is True
    # Clients join health to COHORTS on `key`; the label carries failure text.
    assert [c["key"] for c in body["checks"]] == ["genomeindia", "indigen"]


def test_cohorts_exposes_the_sampling_caveats():
    body = client.get("/api/cohorts").json()
    assert body["cohorts"]["1000genomes"]["sampled_in_india"] is False
    assert body["cohorts"]["genomeindia"]["sampled_in_india"] is True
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
        "genomeindia": {"source": "GenomeIndia (GI-DB)", "status": "unavailable",
                        "reason": "GI-DB upstream database is down",
                        "frequencies": []},
        "gnomad": {"source": "gnomAD v4", "status": "n/a",
                   "reason": "no gene-level endpoint", "frequencies": []},
    },
    "coverage": {**SAMPLE["coverage"], "global_sources_ok": [],
                 "india_sources_failed": ["genomeindia"],
                 "sources_failed": ["genomeindia"]},
    "assessment": {**SAMPLE["assessment"], "label": "GENE_SCAN",
                   "label_text": "Gene query", "score": None,
                   "frequencies_compared": {}},
    "gene_scan": {
        "gene": "MTHFR", "n_variants_in_catalogue": 402,
        "n_with_india_frequency": 402, "n_comparable_to_european": 101,
        "n_india_enriched": 5, "caveat": "Annotated European frequencies.",
        "protein_altering_divergent": [{
            "rsid": "rs2274976", "chrom": "chr1", "pos": 11790870, "ref": "C",
            "alt": "T", "consequence": "nonsynonymous SNV", "maf_india": 0.167,
            "maf_european_annotated": 0.0442, "fold_change_vs_european": 3.78}],
        "india_enriched": [], "top_divergent": [{
            "rsid": "rs2274976", "chrom": "chr1", "pos": 11790870, "ref": "C",
            "alt": "T", "maf_india": 0.167, "maf_european_annotated": 0.0442}],
    },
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
                         "global_population_data", "comparison", "evidence",
                         "literature", "provenance", "limitations"}
    deltas = {d["allele"]: d for d in body["comparison"]["allele_frequency_deltas"]}
    assert deltas["MAF · European ancestry"]["direction"] == "higher_in_global"
    # Nothing to compare against is reported as such, never as a zero.
    assert deltas["MAF · South Asian diaspora"]["direction"] == "unknown"


def test_analyze_gene_keeps_an_unavailable_source_visible(monkeypatch):
    monkeypatch.setattr("app.api.analyze.service.lookup", lambda *a, **k: GENE_SAMPLE)
    body = client.post("/api/analyze", json={"query": "MTHFR"}).json()
    indian = body["indian_population_data"]
    assert indian[0]["provider_id"] == "indigen" and indian[0]["status"] == "ok"
    gidb = next(e for e in indian if e["provider_id"] == "genomeindia")
    assert gidb["status"] == "error", "a down source must never read as no_data"
    row = body["comparison"]["allele_frequency_deltas"][0]
    assert row["allele"] == "rs2274976 C>T"
    assert row["direction"] == "higher_in_indian"
    assert len(body["comparison"]["allele_frequency_deltas"]) == 1  # de-duplicated


def test_analyze_reports_a_pipeline_failure_as_502(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("upstream exploded")

    monkeypatch.setattr("app.api.analyze.service.lookup", boom)
    r = client.post("/api/analyze", json={"query": "MTHFR"})
    assert r.status_code == 502
    assert "upstream exploded" in r.json()["detail"]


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


def test_analyze_stream_counts_only_the_work_a_query_kind_actually_does():
    """The step total must match the sources the pipeline really queries."""
    assert set(service._SOURCE_STEPS) == {"rsid", "variant", "gene", "region"}
    for kind, keys in service._SOURCE_STEPS.items():
        assert keys, kind
        assert set(keys) <= set(service.SOURCE_LABELS), kind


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
