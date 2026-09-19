"""Tests for the Jupyter helpers.

The widget itself needs a live kernel, so what is pinned here is the part that
can silently rot: the data helpers, the HTML renderer, and the guarantee that
report() prints without raising on every result shape -- including the ones
where there is nothing to report.
"""

from __future__ import annotations

from app import notebook

BASE = {
    "query": "rs1799853", "query_type": "rsid", "gene_symbol": "CYP2C9",
    "timestamp": "2026-09-18T12:00:00", "assembly": "GRCh38",
    "safety": "RESEARCH AID ONLY.", "elapsed_seconds": 1.2,
    "sources": {
        "indigen": {"source": "IndiGen", "status": "ok", "reason": None},
        "indigen_vcf": {"source": "IndiGenomes local VCF",
                        "status": "unavailable", "reason": "not configured"},
    },
    "frequencies": [
        {"source": "IndiGen", "population": "IND", "label": "IndiGen",
         "allele": "T", "af": 0.031, "ac": 63, "an": 2050,
         "scope": "india", "sampled_in_india": True},
        {"source": "1000G", "population": "EUR", "label": "EUR", "allele": "T",
         "af": 0.1243, "ac": None, "an": None, "scope": "global",
         "sampled_in_india": False},
    ],
    "coverage": {"verdict": "COMPARABLE", "india_queried": True,
                 "india_sources_ok": ["indigen"], "india_sources_absent": [],
                 "india_sources_failed": ["indigen_vcf"],
                 "global_sources_ok": ["1000genomes"], "global_sources_absent": [],
                 "sources_failed": ["indigen_vcf"], "sources_not_applicable": [],
                 "status_detail": {}, "failure_notice": None},
    "assessment": {
        "query": "rs1799853", "query_type": "rsid",
        "label": "POORLY_TRANSFERABLE", "label_text": "Strong divergence",
        "score": 45.0, "score_meaning": "0-100",
        "frequencies_compared": {
            "india_sampled_maf": 0.031, "european_ancestry_maf": 0.131,
            "diaspora_proxy_maf": 0.0485, "global_maf": 0.0479,
            "india_allele_number": 2050, "european_allele_number": 1243840,
            "proxy_allele_number": 91074, "global_maf_basis": "1000G ALL"},
        "india_log2_fold_change_vs_european": -2.08,
        "diaspora_proxy_relative_error": 0.564,
        "allele_direction_ambiguous": False,
        "india_sources_used": ["IndiGen"], "proxy_sources_used": ["1000G"],
        "signals": [{"signal": "strong_frequency_divergence", "weight": -40,
                     "detail": "4x"}],
        "evidence": ["India-sampled MAF = 0.0310."],
        "method": "MAF-folded comparison"},
}


def _stub(monkeypatch, payload):
    monkeypatch.setattr(notebook.service, "lookup", lambda *a, **k: payload)


def test_report_prints_without_raising(monkeypatch, capsys):
    _stub(monkeypatch, BASE)
    notebook.report("rs1799853")
    printed = capsys.readouterr().out
    assert "POORLY_TRANSFERABLE" in printed
    assert "the diaspora proxy is off by 56%" in printed
    # the honesty line must survive into the notebook output
    assert "NOT evidence" in printed and "indigen_vcf" in printed


def test_report_is_ascii_safe_for_the_windows_console(monkeypatch, capsys):
    """report() is read in cp1252 terminals, where a middle dot raises."""
    _stub(monkeypatch, BASE)
    notebook.report("rs1799853")
    printed = capsys.readouterr().out
    printed.encode("cp1252")  # raises UnicodeEncodeError if a stray dash slips in


def test_report_survives_an_empty_assessment(monkeypatch, capsys):
    payload = dict(BASE)
    payload["assessment"] = dict(BASE["assessment"])
    payload["assessment"].update({
        "label": "INSUFFICIENT_DATA", "score": None, "signals": [],
        "diaspora_proxy_relative_error": None,
        "frequencies_compared": {k: None for k in
                                 BASE["assessment"]["frequencies_compared"]},
        "evidence": ["No India-sampled resource answered."]})
    _stub(monkeypatch, payload)
    notebook.report("rsX")
    assert "INSUFFICIENT_DATA" in capsys.readouterr().out


def test_frequencies_sorts_india_first(monkeypatch):
    _stub(monkeypatch, BASE)
    df = notebook.frequencies("rs1799853")
    assert list(df["scope"])[0] == "india"
    assert bool(df.iloc[0]["sampled_in_india"]) is True


def test_gene_table_is_empty_for_a_variant_query(monkeypatch):
    _stub(monkeypatch, BASE)
    assert notebook.gene_table("rs1799853").empty


def test_gene_table_returns_the_scan(monkeypatch):
    payload = dict(BASE)
    payload["gene_scan"] = {"gene": "CYP2C9", "top_divergent": [
        {"chrom": "chr10", "pos": 94942663, "rsid": "rs548546464",
         "maf_india": 0.058, "maf_european_annotated": 0.0,
         "fold_change_vs_european": None, "european_status": "not observed",
         "consequence": None, "region": "intronic", "india_enriched": True}]}
    _stub(monkeypatch, payload)
    df = notebook.gene_table("CYP2C9")
    assert len(df) == 1
    assert df.iloc[0]["rsid"] == "rs548546464"


def test_html_renderer_escapes_and_includes_the_failure_notice():
    html = notebook._html(BASE)
    assert "POORLY TRANSFERABLE" in html
    assert "Not evidence:" in html and "indigen_vcf" in html
    assert "off by 56%" in html


def test_html_renderer_escapes_markup_in_a_query():
    payload = dict(BASE)
    payload["query"] = "<img src=x onerror=alert(1)>"
    payload["gene_symbol"] = None
    html = notebook._html(payload)
    assert "<img src=x" not in html
    assert "&lt;img" in html
