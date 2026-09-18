"""Source 2 - gnomAD v4 GraphQL. The largest global reference aggregate."""

from __future__ import annotations

import time

from app.config import COHORTS, GNOMAD_API, HEALTH_TIMEOUT
from app.core import cache
from app.core.http import json_body, request
from app.sources.base import Frequency, SourceResult, absent, unavailable

SOURCE = "gnomAD v4"

POPS = {
    "afr": "African / African-American",
    "amr": "Admixed American",
    "asj": "Ashkenazi Jewish",
    "eas": "East Asian",
    "fin": "Finnish",
    "mid": "Middle Eastern",
    "nfe": "Non-Finnish European",
    "sas": "South Asian",
    "remaining": "Remaining",
}

_FIELDS = """
    variant_id rsids chrom pos ref alt
    exome  { ac an homozygote_count populations { id ac an } }
    genome { ac an homozygote_count populations { id ac an } }
"""

_QUERY = """
query V($rsid: String!, $ds: DatasetId!) {
  variant(rsid: $rsid, dataset: $ds) {
""" + _FIELDS + """
  }
}
"""

# A multi-allelic site has several gnomAD variants behind one rsID, and gnomAD
# refuses to guess which one you meant. That is the API working correctly, so it
# must be resolved rather than recorded as an outage.
_QUERY_BY_ID = """
query V($variantId: String!, $ds: DatasetId!) {
  variant(variantId: $variantId, dataset: $ds) {
""" + _FIELDS + """
  }
}
"""

_AMBIGUOUS = "multiple variants found"

# gnomAD sheds load by answering 200 with this in `errors`. It is a transient
# capacity signal, not "variant not found" -- retry it, never report absence.
_TRANSIENT = ("service overloaded", "timed out", "try again", "internal server error")

_CAVEAT = COHORTS["gnomad"]["description"]


def variant(rsid: str, dataset: str = "gnomad_r4", *,
            variant_id: str | None = None) -> SourceResult:
    """Look up by rsID, or directly by gnomAD variant_id ('10-94981296-A-C')
    when an rsID is ambiguous because the site is multi-allelic."""
    if variant_id:
        key = f"gnomad_{dataset}_id_{variant_id}"
        gql, variables = _QUERY_BY_ID, {"variantId": variant_id, "ds": dataset}
    else:
        key = f"gnomad_{dataset}_{rsid}"
        gql, variables = _QUERY, {"rsid": rsid, "ds": dataset}
    payload = cache.get(key)

    if payload is None:
        last_msg = "request failed"
        for attempt in range(4):
            r = request("POST", GNOMAD_API,
                        json={"query": gql, "variables": variables},
                        headers={"Content-Type": "application/json"}, tries=2)
            body = json_body(r)
            if body is None:
                last_msg = "gnomAD unreachable or returned non-JSON"
                time.sleep(2 * (attempt + 1))
                continue

            errors = body.get("errors") or []
            has_variant = bool((body.get("data") or {}).get("variant"))
            if errors and not has_variant:
                msg = str(errors[0].get("message", ""))
                if any(t in msg.lower() for t in _TRANSIENT):
                    last_msg = msg[:180]
                    time.sleep(2.5 * (attempt + 1))
                    continue
                if "not found" in msg.lower():
                    return absent(SOURCE, f"not in gnomAD {dataset}", data={"rsid": rsid})
                if _AMBIGUOUS in msg.lower():
                    # Signalled so the caller can retry with an explicit
                    # variant_id; this is resolvable, not a dead source.
                    res = unavailable(SOURCE, msg[:200])
                    res.data["ambiguous_rsid"] = True
                    return res
                return unavailable(SOURCE, msg[:200])

            payload = body
            cache.put(key, payload)
            break

        if payload is None:
            return unavailable(SOURCE, last_msg)

    v = (payload.get("data") or {}).get("variant")
    if not v:
        return absent(SOURCE, f"not in gnomAD {dataset}", data={"rsid": rsid})

    freqs: list[Frequency] = []
    totals = {}
    for kind in ("exome", "genome"):
        block = v.get(kind)
        if not block:
            continue
        if block.get("an"):
            totals[kind] = {"ac": block.get("ac"), "an": block.get("an"),
                            "af": (block["ac"] / block["an"]) if block["an"] else None}
        for p in block.get("populations") or []:
            pid, ac, an = p.get("id"), p.get("ac"), p.get("an")
            if not an or pid not in POPS:   # skips sex-split duplicates like sas_XX
                continue
            freqs.append(
                Frequency(
                    source=f"gnomAD-{kind}",
                    population=pid.upper(),
                    label=POPS[pid],
                    allele=v.get("alt"),
                    af=ac / an,
                    ac=ac,
                    an=an,
                    scope="india_proxy" if pid == "sas" else "global",
                    sampled_in_india=False,
                )
            )

    return SourceResult(
        source=SOURCE,
        status="ok" if freqs else "absent",
        frequencies=freqs,
        caveat=_CAVEAT,
        data={
            "rsid": rsid,
            "variant_id": v.get("variant_id"),
            "chrom": v.get("chrom"), "pos": v.get("pos"),
            "ref": v.get("ref"), "alt": v.get("alt"),
            "totals": totals,
            "dataset": dataset,
        },
    )


def health() -> tuple[bool, str]:
    r = request("POST", GNOMAD_API, tries=1, timeout=HEALTH_TIMEOUT,
                json={"query": _QUERY, "variables": {"rsid": "rs699", "ds": "gnomad_r4"}},
                headers={"Content-Type": "application/json"})
    body = json_body(r)
    return (bool(body and (body.get("data") or {}).get("variant")), SOURCE)
