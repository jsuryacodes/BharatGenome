"""Source 1 - Ensembl REST: 1000 Genomes frequencies, gene coordinates, VEP."""

from __future__ import annotations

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

_JSON = {"Content-Type": "application/json"}

_CAVEAT = COHORTS["1000genomes"]["description"]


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

    mappings = [
        {
            "chrom": m.get("seq_region_name"),
            "pos": m.get("start"),
            "end": m.get("end"),
            "alleles": m.get("allele_string"),
            "assembly": m.get("assembly_name"),
        }
        for m in data.get("mappings", [])
    ]

    # The ALT allele, so every source can be compared on the same allele.
    alt = None
    if mappings and mappings[0].get("alleles"):
        parts = str(mappings[0]["alleles"]).split("/")
        if len(parts) >= 2:
            alt = parts[1]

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

    return SourceResult(
        source=SOURCE,
        status="ok" if freqs else "absent",
        frequencies=freqs,
        caveat=_CAVEAT,
        data={
            "rsid": rsid,
            "alt_allele": alt,
            "consequence": data.get("most_severe_consequence"),
            "synonyms": (data.get("synonyms") or [])[:10],
            "mappings": mappings,
            "minor_allele": data.get("minor_allele"),
            "maf": data.get("MAF"),
        },
    )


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
