"""MyGene.info - gene symbol normalisation.

Gene nomenclature moves and the literature does not follow. A researcher may
type ``MTHFR``, but also ``CYPIIC9``, ``P450-2C9``, ``FLJ...``, an Entrez ID, an
Ensembl gene ID, or a symbol HGNC renamed years ago. Ensembl's
``/lookup/symbol`` answers only for the *current* official symbol and returns
404 for every alias, so an alias query currently reads as "gene not recognised".

MyGene.info resolves all of them to one canonical record::

    GET /v3/query?q=CYPIIC9&species=human&fields=symbol,alias,entrezgene,...
    -> { "hits": [ { "symbol": "CYP2C9", "alias": [...], "genomic_pos": {...} } ] }

The aliases matter twice over. They normalise the input, and they widen the
PubMed search: a 2004 paper indexes the name that was current in 2004.

Coordinates come back too, which is what lets a gene query reach GI-DB and the
CSIR callset -- both of which answer by genomic window, not by symbol.
"""

from __future__ import annotations

from typing import Any

from app.config import HEALTH_TIMEOUT, MYGENE_API
from app.core import cache
from app.core.http import json_body, request
from app.sources.base import SourceResult, absent, ok, unavailable

SOURCE = "MyGene.info"

_FIELDS = ",".join((
    "symbol", "name", "alias", "entrezgene", "ensembl.gene", "HGNC",
    "genomic_pos", "genomic_pos_hg19", "summary", "type_of_gene", "map_location",
))


def _first_pos(hit: dict[str, Any]) -> dict[str, Any] | None:
    """GRCh38 coordinates. A gene on a patch scaffold returns a *list* here."""
    pos = hit.get("genomic_pos")
    if isinstance(pos, list):
        # Prefer the primary assembly: an alt/patch contig has a longer name.
        pos = min(pos, key=lambda p: len(str(p.get("chr", "")))) if pos else None
    if not isinstance(pos, dict):
        return None
    return {
        "chrom": str(pos.get("chr")) if pos.get("chr") is not None else None,
        "start": pos.get("start"),
        "end": pos.get("end"),
        "strand": pos.get("strand"),
        "ensembl_id": pos.get("ensemblgene"),
    }


def _normalise(hit: dict[str, Any]) -> dict[str, Any]:
    ensembl = hit.get("ensembl") or {}
    if isinstance(ensembl, list):
        ensembl = ensembl[0] if ensembl else {}
    alias = hit.get("alias")
    if isinstance(alias, str):
        alias = [alias]
    return {
        "symbol": hit.get("symbol"),
        "name": hit.get("name"),
        "aliases": sorted(alias or []),
        "entrez_id": str(hit["entrezgene"]) if hit.get("entrezgene") else None,
        "ensembl_id": (ensembl.get("gene") if isinstance(ensembl, dict) else None),
        "hgnc_id": str(hit["HGNC"]) if hit.get("HGNC") else None,
        "type_of_gene": hit.get("type_of_gene"),
        "map_location": hit.get("map_location"),
        "summary": (hit.get("summary") or None),
        "position": _first_pos(hit),
        "score": hit.get("_score"),
    }


def query_gene(term: str) -> SourceResult:
    """Resolve any gene-ish string to one canonical human gene record."""
    term = term.strip()
    key = f"mygene_{term.upper()}"
    payload = cache.get(key)

    if payload is None:
        # The scoped `symbol:` / `alias:` clauses are what keep a query for
        # "CYP2C9" from matching every paper-adjacent gene whose *summary* text
        # mentions it. Free text is kept as the last clause so a genuinely
        # unusual input still has somewhere to land.
        q = (f"symbol:{term} OR alias:{term} OR entrezgene:{term} "
             f"OR ensembl.gene:{term} OR {term}")
        r = request("GET", f"{MYGENE_API}/query",
                    params={"q": q, "species": "human", "fields": _FIELDS,
                            "size": 5, "entrezonly": "false"}, tries=2)
        payload = json_body(r)
        if payload is None:
            return unavailable(SOURCE, "MyGene.info unreachable or returned non-JSON")
        cache.put(key, payload)

    hits = [h for h in (payload.get("hits") or []) if h.get("symbol")]
    if not hits:
        return absent(SOURCE, f"no human gene matches '{term}'",
                      data={"query": term})

    # An exact symbol match outranks a high-scoring alias or free-text hit:
    # MyGene scores "TP53" highest for a query of "P53", which is right, but a
    # query that *is* an official symbol must never resolve to a different gene.
    upper = term.upper()
    exact = [h for h in hits if str(h.get("symbol", "")).upper() == upper]
    best = (exact or hits)[0]
    record = _normalise(best)

    alternatives = [
        {"symbol": h.get("symbol"), "name": h.get("name"), "score": h.get("_score")}
        for h in hits if h is not best
    ][:4]

    matched_on = (
        "symbol" if record["symbol"] and record["symbol"].upper() == upper
        else "alias" if upper in {a.upper() for a in record["aliases"]}
        else "identifier or free text"
    )

    return ok(SOURCE, data={
        "query": term,
        "matched_on": matched_on,
        "gene": record,
        "alternatives": alternatives,
    })


def health() -> tuple[bool, str]:
    r = request("GET", f"{MYGENE_API}/query",
                params={"q": "symbol:CYP2C9", "species": "human", "size": 1},
                tries=1, timeout=HEALTH_TIMEOUT)
    body = json_body(r)
    return (bool(body and body.get("hits")), SOURCE)
