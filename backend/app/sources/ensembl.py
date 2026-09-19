"""Source 1 - Ensembl REST: 1000 Genomes frequencies, gene coordinates, VEP.

Two endpoints carry the 1000 Genomes side of every comparison:

* ``GET /variation/human/{rsid}?pops=1`` - per-population allele frequencies
  for one variant. The batch form, ``POST /variation/homo_sapiens?pops=1`` with
  ``{"ids": [...]}``, returns the same payload for up to
  :data:`MAX_BATCH_IDS` rsIDs in a single request, which is what makes a
  gene-level live cross-reference affordable.
* ``GET /overlap/id/{ENSEMBL_GENE_ID}?feature=variation`` - every variant
  Ensembl places inside a gene. It carries no frequencies, so it answers
  "which variants does the global catalogue know here?" and the batch call
  above answers "and how common are they?".

A gene therefore no longer reports ``n/a`` on the global side: the overlap call
establishes coverage, and the batch call attaches real 1000 Genomes frequencies
to the variants the Indian catalogue ranked highest.
"""

from __future__ import annotations

from typing import Any

from app.config import COHORTS, ENSEMBL_BASE, HEALTH_TIMEOUT
from app.core import cache
from app.core.http import json_body, request
from app.sources.base import Frequency, Scope, SourceResult, absent, ok, unavailable

SOURCE = "1000 Genomes (Ensembl)"

# Every 1000 Genomes "South Asian" cohort is a DIASPORA cohort. None was
# sampled inside India. This single fact is why the PS exists.
SAS_SUBPOPS = {
    "GIH": "Gujarati Indians in Houston, USA",
    "PJL": "Punjabi in Lahore, Pakistan",
    "BEB": "Bengali in Bangladesh",
    "STU": "Sri Lankan Tamil in the UK",
    "ITU": "Indian Telugu in the UK",
}

EUR_POPS = {"EUR", "CEU", "GBR", "FIN", "IBS", "TSI"}

#: Ensembl's documented ceiling for a POST /variation/homo_sapiens body.
MAX_BATCH_IDS = 200

#: The overlap response is one JSON object per variant and a large gene holds
#: tens of thousands of them. Only the identifiers are kept; the frequencies
#: come from the batch call, so the rest of each record is dropped on arrival.
MAX_OVERLAP_VARIANTS = 50_000

_JSON = {"Content-Type": "application/json"}

_CAVEAT = COHORTS["1000genomes"]["description"]


def _population_frequencies(data: dict[str, Any]) -> list[Frequency]:
    """The 1000 Genomes phase 3 rows of one `?pops=1` variant payload."""
    freqs: list[Frequency] = []
    for pop in data.get("populations", []):
        name = pop.get("population", "")
        if not name.startswith("1000GENOMES"):
            continue
        code = name.split(":")[-1]
        scope: Scope = ("india_proxy" if (code in SAS_SUBPOPS or code == "SAS")
                        else "global")
        freqs.append(
            Frequency(
                source="1000G",
                population=code,
                label=SAS_SUBPOPS.get(code, code),
                allele=pop.get("allele"),
                af=pop.get("frequency"),
                ac=pop.get("allele_count"),
                an=None,
                scope=scope,
                sampled_in_india=False,
            )
        )
    return freqs


def _alt_allele(mappings: list[dict[str, Any]]) -> str | None:
    """The ALT allele, so every source can be compared on the same allele."""
    if mappings and mappings[0].get("alleles"):
        parts = str(mappings[0]["alleles"]).split("/")
        if len(parts) >= 2:
            return parts[1]
    return None


def _mappings(data: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "chrom": m.get("seq_region_name"),
            "pos": m.get("start"),
            "end": m.get("end"),
            "alleles": m.get("allele_string"),
            "assembly": m.get("assembly_name"),
        }
        for m in data.get("mappings", [])
    ]


def variant(rsid: str) -> SourceResult:
    key = f"ensembl_variant_{rsid}"
    data = cache.get(key)
    if data is None:
        r = request("GET", f"{ENSEMBL_BASE}/variation/human/{rsid}",
                    params={"pops": 1}, headers=_JSON)
        if r is not None and r.status_code == 404:
            return absent(SOURCE, "not present in Ensembl/dbSNP",
                          data={"rsid": rsid})
        data = json_body(r)
        if data is None:
            return unavailable(SOURCE, "Ensembl unreachable or returned non-JSON")
        cache.put(key, data)

    mappings = _mappings(data)
    freqs = _population_frequencies(data)

    return SourceResult(
        source=SOURCE,
        status="ok" if freqs else "absent",
        frequencies=freqs,
        caveat=_CAVEAT,
        data={
            "rsid": rsid,
            "alt_allele": _alt_allele(mappings),
            "consequence": data.get("most_severe_consequence"),
            "synonyms": (data.get("synonyms") or [])[:10],
            "mappings": mappings,
            "minor_allele": data.get("minor_allele"),
            "maf": data.get("MAF"),
        },
    )


def variants(rsids: list[str]) -> dict[str, list[Frequency]]:
    """1000 Genomes frequencies for many rsIDs, batched.

    ``POST /variation/homo_sapiens?pops=1`` answers up to
    :data:`MAX_BATCH_IDS` identifiers per request with exactly the payload the
    single-variant endpoint returns, so a gene's whole shortlist costs one or
    two round trips instead of one per variant.

    An rsID Ensembl does not know is simply missing from the result. That is
    not the same as "absent from 1000 Genomes", and the caller keeps the two
    apart -- nothing here converts a gap into a frequency.
    """
    wanted = list(dict.fromkeys(r for r in rsids if r and r.startswith("rs")))
    out: dict[str, list[Frequency]] = {}

    pending: list[str] = []
    for rsid in wanted:
        hit = cache.get(f"ensembl_variant_{rsid}")
        if hit is None:
            pending.append(rsid)
        else:
            out[rsid] = _population_frequencies(hit)

    for start in range(0, len(pending), MAX_BATCH_IDS):
        chunk = pending[start:start + MAX_BATCH_IDS]
        r = request("POST", f"{ENSEMBL_BASE}/variation/homo_sapiens",
                    params={"pops": 1}, headers=_JSON, json={"ids": chunk},
                    tries=2)
        payload = json_body(r)
        if not isinstance(payload, dict):
            continue  # unreachable, or an error body: leave these unknown
        for rsid, data in payload.items():
            if not isinstance(data, dict):
                continue
            cache.put(f"ensembl_variant_{rsid}", data)
            out[rsid] = _population_frequencies(data)
    return out


def gene(symbol: str) -> SourceResult:
    key = f"ensembl_gene_{symbol.upper()}"
    data = cache.get(key)
    if data is None:
        r = request("GET", f"{ENSEMBL_BASE}/lookup/symbol/homo_sapiens/{symbol}",
                    headers=_JSON)
        if r is not None and r.status_code in (400, 404):
            return absent("Ensembl gene", f"symbol '{symbol}' not recognised",
                          data={"gene": symbol})
        data = json_body(r)
        if data is None:
            return unavailable("Ensembl gene", "Ensembl unreachable")
        cache.put(key, data)

    return ok(
        "Ensembl gene",
        data={
            "gene": symbol.upper(),
            "ensembl_id": data.get("id"),
            "chrom": data.get("seq_region_name"),
            "start": data.get("start"),
            "end": data.get("end"),
            "strand": data.get("strand"),
            "biotype": data.get("biotype"),
            "description": data.get("description"),
            "assembly": data.get("assembly_name"),
        },
    )


def gene_variations(ensembl_gene_id: str, symbol: str | None = None) -> SourceResult:
    """Every variant Ensembl places inside a gene, via ``/overlap/id``.

    The response carries identifiers and consequences but no frequencies, so
    this call answers coverage -- *is this gene represented in the global
    catalogue at all, and by how many variants?* -- and :func:`variants`
    attaches the frequencies for the ones worth comparing.

    Only the fields the comparison uses are kept. A gene such as CYP2C9 returns
    over twenty thousand records and several megabytes; holding the raw payload
    would cost more memory than the whole rest of a lookup.
    """
    key = f"ensembl_overlap_{ensembl_gene_id}"
    rows = cache.get(key)
    if rows is None:
        r = request("GET", f"{ENSEMBL_BASE}/overlap/id/{ensembl_gene_id}",
                    params={"feature": "variation"}, headers=_JSON, tries=2)
        if r is not None and r.status_code in (400, 404):
            return absent(SOURCE,
                          f"Ensembl has no gene {ensembl_gene_id} to overlap",
                          data={"ensembl_gene_id": ensembl_gene_id})
        payload = json_body(r)
        if not isinstance(payload, list):
            return unavailable(
                SOURCE, "the Ensembl overlap endpoint was unreachable or "
                        "returned a non-JSON body")
        rows = [
            {
                "rsid": v.get("id"),
                "chrom": v.get("seq_region_name"),
                "pos": v.get("start"),
                "end": v.get("end"),
                "alleles": v.get("alleles"),
                "consequence": v.get("consequence_type"),
                "clinical_significance": v.get("clinical_significance") or [],
            }
            for v in payload[:MAX_OVERLAP_VARIANTS]
            if isinstance(v, dict) and v.get("id")
        ]
        cache.put(key, rows)

    if not rows:
        return absent(SOURCE,
                      f"Ensembl lists no variants inside {symbol or ensembl_gene_id}",
                      caveat=_CAVEAT,
                      data={"ensembl_gene_id": ensembl_gene_id})

    return SourceResult(
        source=SOURCE,
        status="ok",
        caveat=_CAVEAT,
        data={
            "ensembl_gene_id": ensembl_gene_id,
            "gene": symbol,
            "basis": "overlap",
            "n_variants_in_ensembl": len(rows),
            "rsids": [r["rsid"] for r in rows],
            "variants": rows,
        },
    )


def gene_for_rsid(rsid: str) -> str | None:
    """rsID -> gene symbol via VEP. Used to widen the literature search:
    papers about rs1799853 nearly always say 'CYP2C9*2', never the rsID."""
    key = f"ensembl_vep_{rsid}"
    data = cache.get(key)
    if data is None:
        r = request("GET", f"{ENSEMBL_BASE}/vep/human/id/{rsid}",
                    headers=_JSON, tries=2)
        data = json_body(r)
        if data is None:
            return None
        cache.put(key, data)
    try:
        for entry in data:
            for tc in entry.get("transcript_consequences", []):
                if tc.get("gene_symbol"):
                    return str(tc["gene_symbol"])
    except Exception:
        pass
    return None


def health() -> tuple[bool, str]:
    r = request("GET", f"{ENSEMBL_BASE}/variation/human/rs699",
                params={"pops": 1}, headers=_JSON, tries=1,
                timeout=HEALTH_TIMEOUT)
    return (json_body(r) is not None, "Ensembl REST")
