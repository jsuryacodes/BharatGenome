"""Literature relevance: what is searched, and what is allowed through.

CYP2C19's MyGene aliases include "CPCJ", which PubMed's automatic term mapping
resolves to the Cleft Palate-Craniofacial Journal, and BRCA1's include "IRIS",
which is also immune reconstitution inflammatory syndrome. Searched loosely,
both put papers about something else entirely at the top of a gene's evidence.
"""

from __future__ import annotations

from app.sources import pubmed


def _paper(pmid, title, abstract="", mesh=()):
    return {"pmid": pmid, "title": title, "abstract": abstract, "mesh_terms": list(mesh),
            "open_access": False, "pmc_id": None, "year": "2024", "authors": [],
            "journal": None, "url": None}


def _search(monkeypatch, papers, tiers=None, **kw):
    """Run `search` against canned esearch/efetch results.

    `tiers` maps a tier name to the PMIDs its query returns; by default every
    paper comes back from the India-specific tier.
    """
    tiers = tiers or {"india_specific": [p["pmid"] for p in papers]}
    order = ["india_specific", "transferability", "broad"]
    calls = iter(order)
    monkeypatch.setattr(pubmed, "_TIER_PAUSE", 0)
    monkeypatch.setattr(pubmed, "_esearch",
                        lambda term, retmax, db="pubmed": tiers.get(next(calls), []))
    monkeypatch.setattr(pubmed, "_efetch",
                        lambda pmids: {p["pmid"]: dict(p) for p in papers
                                       if p["pmid"] in pmids})
    return pubmed.search(kw.pop("query", "CYP2C19"), fulltext=False, **kw)


def test_aliases_are_pinned_to_title_and_abstract():
    clauses = pubmed._clauses("CYP2C19", "CYP2C19",
                              ["CYP2C19", "CPCJ", "P450IIC19"])
    # The symbol keeps automatic term mapping, so its MeSH heading is searched.
    assert clauses[0] == "CYP2C19"
    assert "P450IIC19[tiab]" in clauses


def test_word_like_aliases_are_not_searched():
    clauses = pubmed._clauses("BRCA1", "BRCA1", ["BRCA1", "IRIS", "RNF53", "CPCJ"])
    assert not any("IRIS" in c or "CPCJ" in c for c in clauses)
    assert "RNF53[tiab]" in clauses


def test_protein_changes_are_searched_as_papers_print_them():
    clauses = pubmed._clauses("rs1799853", "CYP2C9", ["p.Arg144Cys"])
    assert "p.Arg144Cys[tiab]" in clauses and "Arg144Cys[tiab]" in clauses


def test_a_paper_that_never_names_the_gene_is_dropped(monkeypatch):
    res = _search(monkeypatch, [
        _paper("1", "CYP2C19*2 and clopidogrel response in Indian patients"),
        _paper("2", "#Cleftlip/Palate: What Is the World Talking About?",
               "Published in CPCJ.", mesh=["India"]),
    ], gene="CYP2C19", terms=["CPCJ"])
    assert [p["pmid"] for p in res["papers"]] == ["1"]
    assert res["n_off_topic_dropped"] == 1


def test_the_gene_named_only_in_mesh_still_counts(monkeypatch):
    res = _search(monkeypatch, [
        _paper("1", "Clopidogrel non-response in South India",
               mesh=["Cytochrome P-450 CYP2C19", "Humans"]),
    ], gene="CYP2C19")
    assert [p["pmid"] for p in res["papers"]] == ["1"]


def test_whole_token_match_only(monkeypatch):
    """The symbol MET must not match 'method'."""
    res = _search(monkeypatch, [_paper("1", "A method for Indian cohorts")],
                  query="MET", gene="MET")
    assert res["status"] == "absent"
    assert "none of which names MET" in res["reason"]


def test_american_indian_is_not_india():
    blob = ("apoe e4 and heart disease in american indian elders. "
            "indian health service clinics. indians, north american").lower()
    assert pubmed._india_relevant(blob) is False
    assert pubmed._india_relevant("cyp2c19 in south india") is True
    assert pubmed._india_relevant("warfarin dosing in north indian patients") is True


def test_india_tier_hit_about_american_indians_is_retiered(monkeypatch):
    res = _search(monkeypatch, [
        _paper("1", "APOE e4 in American Indian tribal elders", "APOE genotyping."),
    ], query="APOE", gene="APOE")
    assert res["papers"][0]["tier"] == "broad"
    assert res["papers"][0]["india_relevant"] is False


def test_named_in_the_title_ranks_above_mentioned_in_passing(monkeypatch):
    res = _search(monkeypatch, [
        _paper("1", "Warfarin dosing in India", "CYP2C19 was also typed."),
        _paper("2", "CYP2C19 variants in India"),
    ], gene="CYP2C19")
    assert [p["pmid"] for p in res["papers"]] == ["2", "1"]
