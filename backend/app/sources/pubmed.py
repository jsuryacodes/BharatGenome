"""Source 5 - PubMed / PMC, the literature-retrieval component.

Query expansion is the whole trick here. A paper about rs1799853 almost never
writes the rsID -- it writes "CYP2C9*2", or "CYP2C9 Arg144Cys", or the symbol
that was current when it was published. Searching the rsID alone finds a handful
of papers by luck. So every search runs over the *normalised* term set --
{rsID, current HGNC symbol, every alias MyGene knows, the protein change} -- in
three tiers: India-focused first, transferability second, broad third. The tier
that produced each hit is reported, so a reader knows which one they are looking
at.

Full text, not just abstracts
-----------------------------
An abstract states a conclusion. The full text states the cohort it was measured
in -- which is the entire question this service asks. So for open-access papers
the PMC record is fetched and its Methods and Results are carried through to the
summarisation step. Without that, an LLM asked "was this measured in Indians?"
is guessing from a title.

Everything here reports what a real search returned. A paper that does not exist
in the retrieved set never reaches the report.
"""

from __future__ import annotations

import time
import xml.etree.ElementTree as ET
from typing import Any

from app.config import (
    EUTILS_BASE,
    NCBI_API_KEY,
    NCBI_EMAIL,
    NCBI_TOOL,
    PMC_FULLTEXT_CHARS,
    PMC_MAX_FULLTEXT,
)
from app.core import cache
from app.core.http import request

SOURCE = "PubMed (NCBI E-utilities)"

INDIA_TERMS = (
    "indian", "india", "south asian", "genomeindia", "genome india", "indigen",
    "dravidian", "indo-european", "tamil", "telugu", "gujarati", "punjabi",
    "bengali", "marathi", "kannada", "malayalam",
)

# Papers that speak directly to transferability, not just to the gene.
TRANSFERABILITY_TERMS = (
    "polygenic risk score", "polygenic score", "prs", "imputation",
    "reference panel", "transferability", "portability", "ancestry",
    "underrepresent", "under-represent", "representation", "eurocentric",
    "european ancestry", "gwas",
)

INDIA_FILTER = (
    '(India[Title/Abstract] OR Indian[Title/Abstract] OR '
    '"South Asian"[Title/Abstract] OR India[MeSH Terms] OR '
    'GenomeIndia OR IndiGen)'
)

TRANSFERABILITY_FILTER = (
    '(polygenic OR imputation OR "reference panel" OR transferability OR '
    'portability OR ancestry OR "genome-wide association")'
)

#: Sections worth carrying into a summary. An LLM asked which cohort a result
#: came from needs the Methods; it does not need the funding statement.
_WANTED_SECTIONS = ("methods", "materials", "results", "discussion",
                    "conclusion", "subjects", "participants", "patients",
                    "study population", "cohort")


def _params(extra: dict[str, Any]) -> dict[str, Any]:
    p = {"tool": NCBI_TOOL, **extra}
    p.setdefault("db", "pubmed")
    if NCBI_EMAIL:
        p["email"] = NCBI_EMAIL
    if NCBI_API_KEY:
        p["api_key"] = NCBI_API_KEY
    return p


#: Without a key NCBI allows 3 requests/second and blocks above it; with one,
#: 10. The pause between tiers is sized to whichever applies.
_TIER_PAUSE = 0.12 if NCBI_API_KEY else 0.35


def _esearch(term: str, retmax: int, db: str = "pubmed") -> list[str]:
    key = f"{db}_search_{term}_{retmax}"
    cached: list[str] | None = cache.get(key)
    if cached is not None:
        return cached
    r = request("GET", f"{EUTILS_BASE}/esearch.fcgi",
                params=_params({"db": db, "term": term, "retmode": "json",
                                "retmax": retmax, "sort": "relevance"}))
    if r is None:
        return []
    try:
        ids: list[str] = r.json().get("esearchresult", {}).get("idlist", [])
    except Exception:
        return []
    cache.put(key, ids)
    return ids


def _text(el: ET.Element | None) -> str:
    return "".join(el.itertext()).strip() if el is not None else ""


def _efetch(pmids: list[str]) -> dict[str, dict[str, Any]]:
    if not pmids:
        return {}
    key = "pubmed_fetch_" + ",".join(sorted(pmids))
    cached: dict[str, dict[str, Any]] | None = cache.get(key)
    if cached is not None:
        return cached

    r = request("GET", f"{EUTILS_BASE}/efetch.fcgi",
                params=_params({"id": ",".join(pmids), "retmode": "xml",
                                "rettype": "abstract"}))
    if r is None:
        return {}
    try:
        root = ET.fromstring(r.text)
    except Exception:
        return {}

    out: dict[str, dict[str, Any]] = {}
    for art in root.findall(".//PubmedArticle"):
        # Scoped, not `.//`. A PubmedArticle embeds its own reference list, and
        # every reference carries a <PMID> and an <ArticleId IdType="doi"> of
        # its own. A descendant search therefore returns the *cited* paper's
        # identifiers as often as the citing one's, which puts a plausible but
        # wrong DOI next to a correct title in the report's reference list.
        pmid_el = art.find("./MedlineCitation/PMID")
        if pmid_el is None or not pmid_el.text:
            continue
        pmid = pmid_el.text
        title = _text(art.find("./MedlineCitation/Article/ArticleTitle"))
        # A structured abstract splits into labelled parts; keeping the labels
        # is what lets a reader (or a summariser) tell a method from a result.
        parts = []
        for node in art.findall("./MedlineCitation/Article/Abstract/AbstractText"):
            label = node.get("Label") or node.get("NlmCategory")
            body = _text(node)
            parts.append(f"{label}: {body}" if label else body)
        abstract = " ".join(p for p in parts if p).strip()

        journal = art.find("./MedlineCitation/Article/Journal/Title")
        # An Element with no children is falsy, so `a or b` silently discards a
        # present-but-empty <Year>. Both lookups need an explicit None test.
        year = art.find("./MedlineCitation/Article/Journal/JournalIssue"
                        "/PubDate/Year")
        if year is None:
            year = art.find("./MedlineCitation/Article/Journal/JournalIssue"
                            "/PubDate/MedlineDate")
        doi = pmc = None
        for aid in art.findall("./PubmedData/ArticleIdList/ArticleId"):
            if aid.get("IdType") == "doi":
                doi = aid.text
            elif aid.get("IdType") == "pmc":
                pmc = aid.text
        if doi is None:
            # Some records carry the DOI only as an <ELocationID> on the article.
            for eloc in art.findall("./MedlineCitation/Article/ELocationID"):
                if eloc.get("EIdType") == "doi":
                    doi = _text(eloc)
                    break

        pub_types = [_text(t) for t in
                     art.findall("./MedlineCitation/Article/PublicationTypeList"
                                 "/PublicationType")]
        mesh = [_text(t) for t in
                art.findall("./MedlineCitation/MeshHeadingList/MeshHeading"
                            "/DescriptorName")]

        out[pmid] = {
            "pmid": pmid,
            "title": title,
            "abstract": abstract[:3000],
            "journal": journal.text if journal is not None else None,
            "year": (year.text or "")[:4] if year is not None else None,
            "authors": [
                f"{a.findtext('LastName', '')} {a.findtext('Initials', '')}".strip()
                for a in art.findall("./MedlineCitation/Article/AuthorList"
                                     "/Author")[:6]
            ],
            "doi": doi,
            "pmc_id": pmc,
            "open_access": bool(pmc),
            "publication_types": pub_types,
            "mesh_terms": mesh[:15],
            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            "pmc_url": (f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmc}/"
                        if pmc else None),
        }
    cache.put(key, out)
    return out


def fetch_fulltext(pmc_id: str) -> dict[str, Any] | None:
    """Open-access full text for one PMC record, section by section.

    Returns None when PMC has no deposited full text. Many records are
    "open access" in the sense of having a PMC id while the body itself is
    under an embargo or a publisher-only licence; that is a real distinction and
    is reported as ``fulltext_available: False`` rather than as an empty paper.
    """
    pmc_id = str(pmc_id).strip()
    if not pmc_id:
        return None
    key = f"pmc_fulltext_{pmc_id}"
    cached = cache.get(key)
    if cached is not None:
        return cached or None

    r = request("GET", f"{EUTILS_BASE}/efetch.fcgi",
                params=_params({"db": "pmc", "id": pmc_id.removeprefix("PMC"),
                                "retmode": "xml"}), tries=2)
    if r is None:
        return None
    try:
        root = ET.fromstring(r.text)
    except Exception:
        return None

    body = root.find(".//body")
    if body is None:
        cache.put(key, {})
        return None

    sections: list[dict[str, str]] = []
    for sec in body.findall(".//sec"):
        heading = _text(sec.find("title"))
        paragraphs = " ".join(_text(p) for p in sec.findall("p"))
        if not paragraphs:
            continue
        sections.append({"heading": heading or "(untitled)",
                         "text": paragraphs})

    if not sections:
        cache.put(key, {})
        return None

    wanted = [s for s in sections
              if any(w in s["heading"].lower() for w in _WANTED_SECTIONS)]
    chosen = wanted or sections

    kept: list[dict[str, str]] = []
    budget = PMC_FULLTEXT_CHARS
    for section in chosen:
        if budget <= 0:
            break
        text = section["text"][:budget]
        budget -= len(text)
        kept.append({"heading": section["heading"], "text": text})

    payload = {
        "pmc_id": pmc_id,
        "sections": kept,
        "n_sections_total": len(sections),
        "truncated": sum(len(s["text"]) for s in chosen) > PMC_FULLTEXT_CHARS,
    }
    cache.put(key, payload)
    return payload


def _expand(query: str, gene: str | None,
            terms: list[str] | None = None) -> list[str]:
    """The term set actually searched, from the normalised query."""
    collected = {query.strip()}
    if gene:
        collected.add(gene)
    for t in terms or []:
        t = (t or "").strip()
        # A one- or two-character "alias" matches half of PubMed; MyGene lists
        # several of them and they drown the tiers in noise.
        if len(t) >= 3:
            collected.add(t)
    return sorted(t for t in collected if t)


def _quote(term: str) -> str:
    """Multi-word terms need quoting or PubMed ANDs the words separately."""
    return f'"{term}"' if " " in term else term


def search(query: str, gene: str | None = None, max_results: int = 8,
           terms: list[str] | None = None,
           fulltext: bool = True) -> dict[str, Any]:
    expanded = _expand(query, gene, terms)
    # Aliases widen recall, but a 40-clause OR is both slow and imprecise, so
    # the search term is capped at the most specific dozen.
    joined = " OR ".join(_quote(t) for t in expanded[:12])

    tiers = [
        ("india_specific", f"({joined}) AND {INDIA_FILTER}"),
        ("transferability", f"({joined}) AND {TRANSFERABILITY_FILTER}"),
        ("broad", f"({joined})"),
    ]

    collected: dict[str, str] = {}   # pmid -> tier it came from
    tiers_run: list[str] = []
    for tier_name, term in tiers:
        tiers_run.append(tier_name)
        for pmid in _esearch(term, max_results):
            collected.setdefault(pmid, tier_name)
        time.sleep(_TIER_PAUSE)
        if len(collected) >= max_results * 2:
            break

    if not collected:
        return {"source": SOURCE, "status": "absent", "query": query,
                "expanded_terms": expanded, "tiers_searched": tiers_run,
                "papers": [], "n_india_relevant": 0, "n_open_access": 0,
                "n_fulltext_retrieved": 0, "n_candidates_considered": 0}

    fetched = _efetch(list(collected))
    if not fetched:
        return {"source": SOURCE, "status": "unavailable", "query": query,
                "reason": "PubMed returned identifiers but no records could be "
                          "fetched; this is a retrieval failure, not an absence "
                          "of literature",
                "expanded_terms": expanded, "tiers_searched": tiers_run,
                "papers": []}

    papers = []
    for pmid, paper in fetched.items():
        blob = (f"{paper['title']} {paper['abstract']} "
                f"{' '.join(paper['mesh_terms'])}").lower()
        paper["tier"] = collected.get(pmid, "broad")
        paper["india_relevant"] = any(t in blob for t in INDIA_TERMS)
        paper["transferability_relevant"] = any(t in blob for t in TRANSFERABILITY_TERMS)
        paper["relevance_score"] = (
            2 * paper["india_relevant"]
            + 2 * paper["transferability_relevant"]
            + 1 * paper["open_access"]
        )
        papers.append(paper)

    papers.sort(key=lambda p: (-p["relevance_score"], -(int(p["year"]) if
                (p.get("year") or "").isdigit() else 0)))
    returned = papers[:max_results]

    # Full text is fetched only for the papers that will actually be shown, and
    # only for the most relevant few: it is the slowest call here by far.
    n_fulltext = 0
    if fulltext:
        for paper in returned[:PMC_MAX_FULLTEXT]:
            if not paper.get("pmc_id"):
                continue
            body = fetch_fulltext(paper["pmc_id"])
            paper["fulltext_available"] = bool(body)
            if body:
                paper["fulltext"] = body
                n_fulltext += 1

    return {
        "source": SOURCE,
        "status": "ok",
        "query": query,
        "expanded_terms": expanded,
        "tiers_searched": tiers_run,
        "papers": returned,
        # Counts describe what is actually returned, not the wider candidate
        # pool -- otherwise the header claims more papers than it lists.
        "n_india_relevant": sum(p["india_relevant"] for p in returned),
        "n_open_access": sum(p["open_access"] for p in returned),
        "n_fulltext_retrieved": n_fulltext,
        "n_candidates_considered": len(papers),
        "api_key_in_use": bool(NCBI_API_KEY),
    }


def health() -> tuple[bool, str]:
    return (bool(_esearch("CYP2C9", 1)), SOURCE)
