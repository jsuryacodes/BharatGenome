"""Source 3 - GenomeIndia GI-DB (9,768 genomes, 83 Indian populations).

The API is documented at https://gidb.igib.res.in/api/docs.php and accepts
exactly two query types::

    {"type": "gene",     "genes":     "CYP2C9"}              # max 5 genes
    {"type": "location", "locations": "chr10:94942290-94942390"}  # max 20, <=100kb

There is **no rsID query type** -- the API answers a rsid request with
``{"error": "Invalid type: rsid", "valid_types": ["gene", "location"]}``. That
error body is still JSON and still HTTP 200, so any client that probes request
shapes and accepts "the first shape that returns JSON" will conclude the
variant is absent from GenomeIndia. It is not; the question was never asked.

So: an rsID is resolved to GRCh38 coordinates via Ensembl first, then looked up
by location, then matched on the ``Existing_variation`` field.
"""

from __future__ import annotations

from typing import Any

from app.config import (
    COHORTS,
    GIDB_MAX_REGION_BP,
    GIDB_QUERY_URL,
    HEALTH_TIMEOUT,
)
from app.core import breaker, cache
from app.core.http import json_body, looks_like_server_crash, request
from app.sources.base import Frequency, SourceResult, not_applicable, unavailable

SOURCE = "GenomeIndia (GI-DB)"
_COHORT = COHORTS["genomeindia"]
_HEADERS = {"Content-Type": "application/json", "Referer": "https://gidb.igib.res.in/"}


_BREAKER = "gidb"


def _post(body: dict[str, Any], *, timeout: int | None = None,
          tries: int = 2) -> tuple[Any | None, str | None]:
    """Returns (payload, error_reason). Exactly one is non-None.

    `timeout` and `tries` are overridable so the health probe can ask a much
    shorter question than a data query does.
    """
    if breaker.is_open(_BREAKER):
        prior = breaker.last_reason(_BREAKER) or "repeated failures"
        return None, (f"GI-DB skipped: {prior} (retrying in "
                      f"{breaker.cooldown_remaining(_BREAKER)}s)")

    kw: dict[str, Any] = {}
    if timeout is not None:
        kw["timeout"] = timeout
    r = request("POST", GIDB_QUERY_URL, json=body, headers=_HEADERS,
                tries=tries, **kw)
    if r is None:
        breaker.record_failure(_BREAKER, "GI-DB unreachable")
        return None, "GI-DB unreachable"

    crash = looks_like_server_crash(r)
    if crash:
        breaker.record_failure(_BREAKER, f"GI-DB {crash}")
        return None, f"GI-DB {crash}"

    payload = json_body(r)
    if payload is None:
        reason = f"GI-DB returned a non-JSON body (HTTP {r.status_code})"
        breaker.record_failure(_BREAKER, reason)
        return None, reason
    if isinstance(payload, dict) and payload.get("error"):
        # A rejected query is the server working correctly, so it must not
        # count against the breaker -- only transport and server faults do.
        return None, f"GI-DB rejected the query: {payload['error']}"

    breaker.record_success(_BREAKER)
    return payload, None


def _normalise(v: dict[str, Any]) -> dict[str, Any]:
    """GI-DB's documented variant record -> our field names."""
    def num(x: Any) -> float | None:
        try:
            return float(x)
        except (TypeError, ValueError):
            return None

    return {
        "gidb_id": v.get("GIDB_ID"),
        "rsid": v.get("Existing_variation"),
        "chrom": v.get("CHROM"),
        "pos": v.get("POS"),
        "ref": v.get("REF"),
        "alt": v.get("ALT"),
        "gene": v.get("SYMBOL"),
        "af_india": num(v.get("freq")),
        "an": num(v.get("AN")),
        "n_samples": num(v.get("NS")),
        "n_called": num(v.get("NS_GT")),
        "hom_minor": v.get("HOM_A1"),
        "hom_major": v.get("HOM_A2"),
        "het": v.get("HET"),
        "consequence": v.get("Consequence"),
        "impact": v.get("IMPACT"),
        "hgvsp": v.get("HGVSp"),
        "hgvsc": v.get("HGVSc"),
        "clinvar": v.get("ClinVar"),
        "clinvar_sig": v.get("ClinVar_CLNSIG"),
        "clinvar_disease": v.get("ClinVar_CLNDN"),
    }


def _frequencies(variants: list[dict[str, Any]]) -> list[Frequency]:
    return [
        Frequency(
            source="GenomeIndia",
            population="IND",
            label=f"GenomeIndia ({_COHORT['n_genomes']:,} genomes, 83 populations)",
            allele=v["alt"],
            af=v["af_india"],
            ac=None,
            an=int(v["an"]) if v["an"] else None,
            scope="india",
            sampled_in_india=True,
        )
        for v in variants
        if v["af_india"] is not None
    ]


def by_location(region: str) -> SourceResult:
    """region: 'chrN:start-end', at most 100 kb wide."""
    try:
        chrom, span = region.split(":")
        start, end = (int(x) for x in span.split("-"))
    except Exception:
        return unavailable(SOURCE, f"malformed region '{region}'")
    if end - start > GIDB_MAX_REGION_BP:
        return unavailable(
            SOURCE,
            f"region spans {end - start:,} bp; GI-DB allows {GIDB_MAX_REGION_BP:,} bp",
        )

    key = f"gidb_location_{region}"
    payload = cache.get(key)
    if payload is None:
        payload, err = _post({"type": "location", "locations": region})
        if err or payload is None:
            return unavailable(SOURCE, err or "GI-DB returned no payload")
        cache.put(key, payload)

    block = (payload.get("results") or {}).get(region) or {}
    variants = [_normalise(v) for v in block.get("variants", [])]
    return SourceResult(
        source=SOURCE,
        status="ok" if variants else "absent",
        frequencies=_frequencies(variants),
        caveat=_COHORT["description"],
        data={
            "query_type": "location",
            "query": region,
            "count": block.get("count", len(variants)),
            "variants": variants[:200],
        },
    )


def by_gene(symbol: str) -> SourceResult:
    key = f"gidb_gene_{symbol.upper()}"
    payload = cache.get(key)
    if payload is None:
        payload, err = _post({"type": "gene", "genes": symbol.upper()})
        if err or payload is None:
            return unavailable(SOURCE, err or "GI-DB returned no payload")
        cache.put(key, payload)

    block = (payload.get("results") or {}).get(symbol.upper()) or {}
    if not block:
        for v in (payload.get("results") or {}).values():
            block = v
            break
    variants = [_normalise(v) for v in block.get("variants", [])]
    return SourceResult(
        source=SOURCE,
        status="ok" if variants else "absent",
        frequencies=_frequencies(variants),
        caveat=_COHORT["description"],
        data={
            "query_type": "gene",
            "query": symbol.upper(),
            "count": block.get("count", len(variants)),
            "variants": variants[:200],
        },
    )


def by_rsid(rsid: str, chrom: str | None, pos: int | None) -> SourceResult:
    """GI-DB has no rsID endpoint -- resolve via coordinates, then match."""
    if not chrom or not pos:
        return not_applicable(
            SOURCE,
            "GI-DB supports gene and location queries only; GRCh38 coordinates "
            "for this rsID could not be resolved, so it could not be asked.",
        )

    chrom = str(chrom)
    if not chrom.startswith("chr"):
        chrom = f"chr{chrom}"
    region = f"{chrom}:{max(int(pos) - 50, 1)}-{int(pos) + 50}"

    result = by_location(region)
    if result.status != "ok":
        # An unavailable region query stays unavailable. Absence of the whole
        # +/-50bp window is genuine absence of the variant.
        result.data["resolved_from_rsid"] = rsid
        return result

    exact = [
        v for v in result.data.get("variants", [])
        if str(v.get("pos")) == str(pos)
        or (v.get("rsid") and rsid.lower() in str(v["rsid"]).lower())
    ]
    matched = [v for v in exact if v["af_india"] is not None]

    return SourceResult(
        source=SOURCE,
        status="ok" if matched else "absent",
        frequencies=_frequencies(matched),
        caveat=_COHORT["description"],
        reason=None if matched else (
            f"{rsid} not reported in the GenomeIndia catalogue at {chrom}:{pos}"
        ),
        data={
            "query_type": "rsid->location",
            "query": rsid,
            "region_queried": region,
            "variants_in_window": result.data.get("count"),
            "variants": exact[:20],
            "resolved_from_rsid": rsid,
        },
    )


def health() -> tuple[bool, str]:
    payload, err = _post({"type": "location", "locations": "chr17:43044295-43044395"},
                         timeout=HEALTH_TIMEOUT, tries=1)
    return (payload is not None, f"{SOURCE}" + (f" - {err}" if err else ""))
