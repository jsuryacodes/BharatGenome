"""The three things the model is asked to write, and what it is given for each.

Each task gets a *narrow* payload rather than the whole lookup response. That is
deliberate on two counts. A 3,000-variant gene scan does not fit in a prompt and
does not need to: the scan already ranked it, and only the ranking matters. And
a smaller payload makes it much harder for the model to wander into a number
nobody asked about.

Every task returns an LLMResult. A failure in one does not stop the others, and
the report renders whichever came back.
"""

from __future__ import annotations

from typing import Any

from app.llm import client
from app.llm.providers import LLMResult

#: How much of a paper the model sees. An abstract answers "what did they
#: claim"; the Methods answer "in whom did they measure it", which is the
#: question this whole service asks. Both are kept, and both are capped so a
#: dozen papers cannot crowd out the frequency data they are meant to explain.
_ABSTRACT_CHARS = 1400
_FULLTEXT_CHARS = 3500


def _papers_payload(literature: dict[str, Any] | None,
                    limit: int = 10) -> list[dict[str, Any]]:
    if not literature or literature.get("status") != "ok":
        return []
    out = []
    for paper in (literature.get("papers") or [])[:limit]:
        entry = {
            "pmid": paper.get("pmid"),
            "title": paper.get("title"),
            "year": paper.get("year"),
            "journal": paper.get("journal"),
            "authors": paper.get("authors", [])[:4],
            "doi": paper.get("doi"),
            "open_access": paper.get("open_access"),
            "search_tier": paper.get("tier"),
            "mentions_india_or_south_asia": paper.get("india_relevant"),
            "mentions_transferability": paper.get("transferability_relevant"),
            "abstract": (paper.get("abstract") or "")[:_ABSTRACT_CHARS] or None,
        }
        body = paper.get("fulltext")
        if body:
            budget = _FULLTEXT_CHARS
            sections = []
            for sec in body.get("sections", []):
                if budget <= 0:
                    break
                text = sec["text"][:budget]
                budget -= len(text)
                sections.append({"heading": sec["heading"], "text": text})
            entry["open_access_fulltext_excerpts"] = sections
        out.append(entry)
    return out


def _frequency_payload(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Only rows that carry a frequency; the rest are noise in a prompt."""
    return [
        {k: row.get(k) for k in
         ("source", "population", "label", "allele", "af", "ac", "an",
          "scope", "sampled_in_india")}
        for row in result.get("frequencies", [])
        if row.get("af") is not None
    ]


def _source_states(result: dict[str, Any]) -> dict[str, Any]:
    return {
        name: {"status": src.get("status"), "reason": src.get("reason"),
               "caveat": src.get("caveat")}
        for name, src in (result.get("sources") or {}).items()
    }


def comparison_summary(result: dict[str, Any]) -> LLMResult:
    """The cross-database comparison, in prose."""
    assessment = result.get("assessment") or {}
    payload = {
        "query": result.get("query"),
        "normalised_query": result.get("normalized"),
        "gene_symbol": result.get("gene_symbol"),
        "position": result.get("position"),
        "source_states": _source_states(result),
        "coverage": result.get("coverage"),
        "frequencies": _frequency_payload(result),
        "assessment": {k: assessment.get(k) for k in
                       ("label", "label_text", "score", "score_meaning",
                        "frequencies_compared", "india_log2_fold_change_vs_european",
                        "diaspora_proxy_relative_error", "allele_direction_ambiguous",
                        "india_sources_used", "proxy_sources_used", "signals",
                        "evidence", "cohort_basis", "method")},
        "cohorts": result.get("cohort_metadata"),
    }
    scan = result.get("gene_scan")
    if scan:
        gene_scan: dict[str, Any] = {
            k: scan.get(k) for k in
            ("gene", "n_variants_in_catalogue", "n_with_india_frequency",
             "n_comparable_to_european", "n_india_enriched", "thresholds", "caveat")
        }
        gene_scan["top_divergent"] = (scan.get("top_divergent") or [])[:10]
        gene_scan["india_enriched"] = (scan.get("india_enriched") or [])[:10]
        gene_scan["protein_altering_divergent"] = (
            scan.get("protein_altering_divergent") or []
        )[:10]
        payload["gene_scan"] = gene_scan

    return client.complete(
        "Compare what each database says about this query, for the Comparison "
        "section of a research report.\n\n"
        "Cover, in this order:\n"
        "1. What was actually queried, and any normalisation that changed it.\n"
        "2. Which sources answered, which found nothing, and which could not be "
        "reached. Be explicit that the last group is not evidence of absence.\n"
        "3. The India-sampled frequencies against the European-ancestry and "
        "global figures, naming the cohort behind each number and its size.\n"
        "4. Whether the diaspora South-Asian proxy tracked the India-sampled "
        "value, and what that implies for anyone using the proxy as a stand-in.\n"
        "5. What this means for a tool -- a PRS, an imputation panel, a "
        "clinical annotation -- built on European-ancestry reference data.\n\n"
        "Four to seven short paragraphs, no headings, no bullet lists. Quote "
        "the figures from the payload exactly as given.",
        payload=payload,
    )


def literature_summary(result: dict[str, Any]) -> LLMResult:
    """The literature survey, as a narrative with PMIDs."""
    literature = result.get("literature") or {}
    papers = _papers_payload(literature)
    if not papers:
        return LLMResult(
            status="not_configured",
            reason="no papers were retrieved, so there is nothing to summarise",
        )

    payload = {
        "query": result.get("query"),
        "gene_symbol": result.get("gene_symbol"),
        "search_terms_used": literature.get("expanded_terms"),
        "search_tiers": literature.get("tiers_searched"),
        "n_candidates_considered": literature.get("n_candidates_considered"),
        "papers": papers,
        "assessment_label": (result.get("assessment") or {}).get("label"),
        "india_sampled_maf": ((result.get("assessment") or {})
                              .get("frequencies_compared", {})
                              .get("india_sampled_maf")),
    }

    return client.complete(
        "Write the Literature Survey section of a research report from these "
        "retrieved papers.\n\n"
        "Group them by what they actually establish rather than listing them "
        "one by one. Say plainly which were conducted in Indian cohorts and "
        "which were not -- that distinction is the point of this section. "
        "Where the payload includes open-access full text, use the Methods to "
        "state the population a finding was measured in. Note where the "
        "literature and the frequency data point the same way and where they "
        "do not, and name what is missing: if no retrieved study measured this "
        "in an India-sampled cohort, say so directly.\n\n"
        "Cite every claim with (PMID: nnnnnnnn). Use only the PMIDs in the "
        "payload. Three to six paragraphs, no headings.",
        payload=payload,
    )


def executive_summary(result: dict[str, Any],
                      comparison: LLMResult | None = None,
                      literature: LLMResult | None = None) -> LLMResult:
    """The opening the reader reads first and often only."""
    assessment = result.get("assessment") or {}
    lit = result.get("literature") or {}
    payload = {
        "query": result.get("query"),
        "query_type": result.get("query_type"),
        "gene_symbol": result.get("gene_symbol"),
        "coverage_verdict": (result.get("coverage") or {}).get("verdict"),
        "india_queried": (result.get("coverage") or {}).get("india_queried"),
        "assessment": {k: assessment.get(k) for k in
                       ("label", "label_text", "score", "frequencies_compared",
                        "india_log2_fold_change_vs_european", "evidence",
                        "cohort_basis", "allele_direction_ambiguous")},
        "n_papers_retrieved": len(lit.get("papers") or []),
        "n_papers_india_relevant": lit.get("n_india_relevant"),
        "comparison_section": comparison.text if comparison and comparison.ok else None,
        "literature_section": literature.text if literature and literature.ok else None,
    }

    return client.complete(
        "Write the Executive Summary that opens this report.\n\n"
        "Lead with the finding, not with what the tool does. State the "
        "representation verdict, the evidence it rests on, and what a "
        "researcher should do differently because of it. If the evidence is "
        "thin or a key source could not be reached, that belongs in the first "
        "two sentences rather than in a caveat at the end.\n\n"
        "Then give three to five bullet points, each one a specific finding "
        "with its figure attached.\n\n"
        "Under 300 words. No preamble, no restatement of the question.",
        payload=payload,
        max_tokens=2000,
    )
