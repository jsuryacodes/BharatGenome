"""The report layer.

Two properties are worth pinning. A report generated without an LLM must still
carry every measured result, with each missing section saying why -- a silently
absent section reads as "nothing to report", which is a different claim. And
the model must never be the source of a number.
"""

from __future__ import annotations

import pytest

from app.llm import client as llm_client
from app.llm import summarize
from app.llm.providers import LLMResult
from app.report import builder, render

LOOKUP = {
    "query": "rs1799853",
    "query_type": "rsid",
    "gene_symbol": "CYP2C9",
    "position": {"chrom": "10", "pos": 94942290},
    "assembly": "GRCh38 / hg38 across all sources (no liftover applied)",
    "timestamp": "2026-09-19T00:00:00",
    "safety": "RESEARCH AID ONLY.",
    "elapsed_seconds": 9.1,
    "normalized": {
        "raw": "rs1799853", "kind": "rsid", "canonical": "rs1799853",
        "status": "ok", "rsid": "rs1799853", "gene_symbol": "CYP2C9",
        "gene_aliases": ["CYP2C", "P450-2C9"], "chrom": "10", "pos": 94942290,
        "ref": "C", "alt": "T", "hgvs_genomic": ["NC_000010.11:g.94942290C>T"],
        "hgvs_coding": [], "hgvs_protein": ["ENSP00000260682.6:p.Arg144Cys"],
        "spdi": [], "region": None, "notes": ["Pinned to the ALT allele 'T'."],
        "literature_terms": ["CYP2C9"], "alternate_alleles": [],
        "other_ids": [], "vcf_string": "10-94942290-C-T",
    },
    "sources": {
        "indigen": {"source": "IndiGen (CSIR-IGIB)", "status": "ok",
                    "reason": None, "caveat": "1,029 Indian genomes."},
        "indigen_vcf": {"source": "IndiGenomes local VCF",
                        "status": "unavailable",
                        "reason": "IndiGenomes local VCF is not configured",
                        "caveat": None},
        "gnomad": {"source": "gnomAD v4", "status": "ok", "reason": None,
                   "caveat": None},
    },
    "frequencies": [
        {"source": "IndiGen", "population": "IND", "label": "IndiGen",
         "allele": "T", "af": 0.031, "ac": 63, "an": 2050, "scope": "india",
         "sampled_in_india": True},
        {"source": "gnomAD", "population": "nfe", "label": "Non-Finnish European",
         "allele": "T", "af": 0.131, "ac": 1000, "an": 7600, "scope": "global",
         "sampled_in_india": False},
    ],
    "coverage": {
        "verdict": "COMPARABLE - present in both.",
        "india_queried": True, "india_sources_ok": ["indigen"],
        "india_sources_absent": [], "india_sources_failed": ["indigen_vcf"],
        "global_sources_ok": ["gnomad"], "global_sources_absent": [],
        "sources_failed": ["indigen_vcf"], "sources_not_applicable": [],
        "status_detail": {}, "failure_notice": "Treat as unknown.",
    },
    "assessment": {
        "label": "POORLY_TRANSFERABLE",
        "label_text": "Strong frequency divergence",
        "score": 45.0, "score_meaning": "0-100.",
        "frequencies_compared": {
            "india_sampled_maf": 0.031, "european_ancestry_maf": 0.131,
            "diaspora_proxy_maf": 0.048, "global_maf": 0.048,
            "india_allele_number": 2050, "european_allele_number": 7600,
            "proxy_allele_number": 91074, "global_maf_basis": "1000G ALL",
        },
        "india_log2_fold_change_vs_european": -2.08,
        "allele_direction_ambiguous": False,
        "evidence": ["India-sampled MAF = 0.0310."],
        "signals": [{"signal": "strong_frequency_divergence",
                     "detail": "4.2x", "weight": -40}],
        "cohort_basis": "Based on IndiGen (1,029 genomes).",
        "method": "MAF-folded comparison.",
    },
    "literature": {
        "source": "PubMed", "status": "ok", "query": "rs1799853",
        "expanded_terms": ["CYP2C9", "rs1799853"],
        "tiers_searched": ["india_specific"], "n_india_relevant": 1,
        "n_open_access": 1, "n_candidates_considered": 12,
        "papers": [{
            "pmid": "12345678", "title": "CYP2C9 variants in an Indian cohort",
            "abstract": "We genotyped...", "journal": "J Test", "year": "2020",
            "authors": ["Rao S", "Iyer K"], "doi": "10.1/x", "pmc_id": "PMC1",
            "open_access": True, "fulltext_available": True,
            "url": "https://pubmed.ncbi.nlm.nih.gov/12345678/",
            "pmc_url": None, "tier": "india_specific", "india_relevant": True,
            "transferability_relevant": False, "relevance_score": 3,
            "mesh_terms": [], "publication_types": [],
            "fulltext": {"pmc_id": "PMC1", "sections": [
                {"heading": "Methods", "text": "1,029 unrelated Indians."}]},
        }],
    },
}


@pytest.fixture
def no_llm(monkeypatch):
    monkeypatch.setattr(llm_client, "LLM_ENABLED", False)
    monkeypatch.setattr(builder.llm_client, "LLM_ENABLED", False)


@pytest.fixture
def built(monkeypatch, no_llm):
    monkeypatch.setattr(builder.service, "lookup",
                        lambda *a, **kw: dict(LOOKUP))
    return builder.build("rs1799853", narrative=False)


# --- degradation without a model ---------------------------------------------

def test_report_is_complete_without_an_llm(built):
    assert built["headline"]["label"] == "POORLY_TRANSFERABLE"
    assert built["headline"]["score"] == 45.0
    assert built["data"]["frequencies"]
    assert built["data"]["assessment"]["frequencies_compared"][
        "india_sampled_maf"] == 0.031


def test_missing_sections_state_a_reason_rather_than_vanishing(built):
    for section in built["sections"].values():
        assert section["text"] is None
        assert section["status"] != "ok"
        assert section["reason"]


def test_markdown_says_why_a_section_is_missing(built):
    md = render.to_markdown(built)
    assert "## Executive summary" in md
    assert "This section was not generated" in md
    assert "measured results elsewhere in this report are unaffected" in md


# --- provenance --------------------------------------------------------------

def test_unavailable_source_is_never_shown_as_evidence(built):
    rows = {r["key"]: r for r in built["data"]["sources"]}
    assert rows["indigen_vcf"]["status"] == "unavailable"
    assert rows["indigen_vcf"]["is_evidence"] is False
    assert rows["indigen"]["is_evidence"] is True


def test_india_sampled_sources_are_listed_first(built):
    scopes = [r["sampled_in_india"] for r in built["data"]["sources"]]
    assert scopes == sorted(scopes, reverse=True)


def test_limitations_name_the_source_that_failed_in_this_run(built):
    joined = " ".join(built["limitations"])
    assert "indigen_vcf" in joined
    assert "never as absence" in joined


def test_markdown_carries_the_numbers_and_the_citation(built):
    md = render.to_markdown(built)
    assert "0.0310" in md                      # India-sampled AF
    assert "0.1310" in md                      # European AF
    assert "PMID [12345678]" in md
    assert "IndiGenomes local VCF is not configured" in md
    assert "**yes**" in md                     # the India-sampled row is marked


def test_markdown_renders_with_a_narrative(monkeypatch, built):
    built["sections"]["comparison"] = {
        "title": "Cross-database comparison", "text": "The Indian MAF is lower.",
        "status": "ok", "reason": None, "model": "claude-opus-5",
        "provider": "anthropic", "usage": {},
    }
    md = render.to_markdown(built)
    assert "_Written by claude-opus-5._" in md
    assert "The Indian MAF is lower." in md


# --- the model is given figures, and is told not to invent any ---------------

def test_summariser_payload_carries_the_computed_figures(monkeypatch):
    captured = {}

    def fake_complete(instruction, *, payload=None, max_tokens=None):
        captured["payload"] = payload
        return LLMResult(status="ok", text="ok", model="stub", provider="stub")

    monkeypatch.setattr(summarize.client, "complete", fake_complete)
    summarize.comparison_summary(LOOKUP)

    payload = captured["payload"]
    assert payload["assessment"]["frequencies_compared"][
        "india_sampled_maf"] == 0.031
    # The coverage states must travel with the numbers, or the model cannot
    # tell "absent" from "could not be queried".
    assert payload["source_states"]["indigen_vcf"]["status"] == "unavailable"


def test_literature_payload_includes_open_access_methods(monkeypatch):
    captured = {}

    def fake_complete(instruction, *, payload=None, max_tokens=None):
        captured["payload"] = payload
        return LLMResult(status="ok", text="ok", model="stub", provider="stub")

    monkeypatch.setattr(summarize.client, "complete", fake_complete)
    summarize.literature_summary(LOOKUP)

    paper = captured["payload"]["papers"][0]
    assert paper["pmid"] == "12345678"
    assert paper["open_access_fulltext_excerpts"][0]["heading"] == "Methods"


def test_literature_summary_is_skipped_when_nothing_was_retrieved():
    result = summarize.literature_summary({"literature": {"status": "absent",
                                                          "papers": []}})
    assert result.ok is False
    assert "nothing to summarise" in (result.reason or "")


def test_system_prompt_forbids_invented_figures_and_citations():
    from app.llm.providers import SYSTEM_PROMPT
    assert "Never state a genomic figure that is not in the payload" in SYSTEM_PROMPT
    assert "Never cite a paper that is not in the payload" in SYSTEM_PROMPT
    assert "`unavailable` and `n/a` are not" in SYSTEM_PROMPT
