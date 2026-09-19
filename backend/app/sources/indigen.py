"""Source 4 - IndiGen / IndiGenomes (CSIR-IGIB, 1,029 healthy Indian genomes).

Primary access is the live IndiGen browser API::

    POST https://clingen.igib.res.in/indigen/data.php
    {"Name": "rs1799853" | "CYP2C9" | "chr10:94942290:C:T"}
    -> {"mydata": [ {... 173 annotation fields ...} ]}

The IndiGen *cohort's own* allele frequency is not one of the named annotation
columns -- those are 1000G/gnomAD/ExAC values carried over by ANNOVAR. The
cohort frequency lives in the raw VCF ``Info`` string, e.g.
``AC=63;AF=0.031;AN=2050``. Reading ``gnomAD_exome_SAS`` and calling it the
Indian frequency would silently substitute a diaspora number for the very
India-sampled number this tool exists to surface.

A local VCF may be configured as a supplement, but is never required: if the
file is missing, or is the Alu-insertion subset rather than the SNV callset,
this source reports ``unavailable`` rather than claiming the variant is absent.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from typing import Any

from app.config import COHORTS, HEALTH_TIMEOUT, INDIGEN_QUERY_URL, VCF_FILE_PATH
from app.core import breaker, cache
from app.core.http import json_body, looks_like_server_crash, request
from app.sources.base import Frequency, SourceResult, absent, unavailable

SOURCE = "IndiGen (CSIR-IGIB)"
_COHORT = COHORTS["indigen"]
_HEADERS = {"Content-Type": "application/json",
            "Referer": "https://clingen.igib.res.in/indigen/"}

#: IndiGen is the only India-sampled allele-frequency source, and it is a
#: PHP-backed service that can stop answering for a whole session. Re-paying
#: the full retry-and-backoff cost on every query while it is down is what
#: turns a cold lookup into a stall. The breaker changes how fast the outage is
#: reported, never what is reported: a short-circuited call is still
#: ``unavailable``, which is not evidence of absence.
_BREAKER = "indigen"

_MIN_PLAUSIBLE_VCF_VARIANTS = 100_000  # the SNV callset holds ~55.9M

_vcf_index: dict[str, int] | None = None
_vcf_index_size = 0


def _parse_info(info: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in (info or "").split(";"):
        if "=" in item:
            k, v = item.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def _cohort_frequency(rec: dict[str, Any]) -> tuple[float | None, int | None, int | None]:
    """(af, ac, an) for the IndiGen cohort itself, from the raw VCF INFO."""
    info = _parse_info(str(rec.get("Info", "")))

    def num(key: str, cast: Callable[[str], Any]) -> Any:
        raw = info.get(key)
        if raw in (None, "", "."):
            return None
        try:
            return cast(str(raw).split(",")[0])
        except (TypeError, ValueError):
            return None

    af, ac, an = num("AF", float), num("AC", int), num("AN", int)
    # The INFO AF is rounded to three decimals, so 21/2058 and 20/2050 both read
    # "0.010" and a gene's rare variants all look alike. The counts are exact.
    if ac is not None and an:
        af = ac / an
    return af, ac, an


def _to_frequency(rec: dict[str, Any]) -> Frequency | None:
    af, ac, an = _cohort_frequency(rec)
    if af is None:
        return None
    return Frequency(
        source="IndiGen",
        population="IND",
        label=f"IndiGen ({_COHORT['n_genomes']:,} Indian genomes, CSIR-IGIB)",
        allele=rec.get("Alt") or rec.get("Alt_VCF"),
        af=af,
        ac=ac,
        an=an,
        scope="india",
        sampled_in_india=True,
    )


def _annot_af(rec: dict[str, Any], *keys: str) -> float | None:
    """A frequency carried in the IndiGen record's own ANNOVAR annotation.

    These are 1000G / gnomAD / ExAC values, not IndiGen cohort values. They are
    kept because they let a gene-level scan compare every variant against its
    European frequency in a single request, but they are always reported under
    their own field names so the two can never be confused.
    """
    for k in keys:
        raw = rec.get(k)
        if raw is None or raw in ("", ".", "NA"):
            continue
        try:
            return float(raw)
        except (TypeError, ValueError):
            continue
    return None


def _clean(value: Any) -> Any:
    """ANNOVAR writes '.' for 'no value'. Left as-is it reads as real content
    in a report column, so it is normalised to None at the boundary."""
    if value in (None, "", ".", "NA", "unknown"):
        return None
    return value


def _summarise(rec: dict[str, Any]) -> dict[str, Any]:
    af, ac, an = _cohort_frequency(rec)
    return {
        "af_european_annotated": _annot_af(
            rec, "gnomAD_exome_NFE", "gnomAD_V3_AF_nfe", "thousandg2015aug_eur"),
        "af_sas_proxy_annotated": _annot_af(
            rec, "gnomAD_exome_SAS", "gnomAD_V3_AF_sas", "thousandg2015aug_sas"),
        "af_global_annotated": _annot_af(
            rec, "gnomAD_exome_ALL", "gnomAD_V3_AF", "thousandg2015aug_all"),
        "chrom": rec.get("Chr"),
        "pos": rec.get("Start"),
        "ref": rec.get("Ref"),
        "alt": rec.get("Alt"),
        "rsid": _clean(rec.get("avsnp150")),
        "gene": _clean(rec.get("Gene_refGene")),
        "region": _clean(rec.get("Func_refGene")),
        "consequence": _clean(rec.get("ExonicFunc_refGene")),
        "aa_change": _clean(rec.get("AAChange_refGene")),
        "af_india": af,
        "ac": ac,
        "an": an,
        "clinvar_sig": _clean(rec.get("Clinical_significance")),
        "clinvar_disease": _clean(rec.get("Clinvar_disease_details")),
        "cadd_phred": _clean(rec.get("CADD_phred")),
        "sift_pred": _clean(rec.get("SIFT_pred")),
        "polyphen_pred": _clean(rec.get("Polyphen2_HVAR_pred")),
    }


def query(term: str, max_records: int = 5000) -> SourceResult:
    """term: an rsID, a gene symbol, or 'chrN:pos:ref:alt'."""
    key = f"indigen_{term}"
    rows = cache.get(key)

    if rows is None:
        if breaker.is_open(_BREAKER):
            prior = breaker.last_reason(_BREAKER) or "repeated failures"
            return unavailable(
                SOURCE, f"IndiGen skipped: {prior} (retrying in "
                        f"{breaker.cooldown_remaining(_BREAKER)}s)")

        r = request("POST", INDIGEN_QUERY_URL, json={"Name": term}, headers=_HEADERS)
        if r is None:
            breaker.record_failure(_BREAKER, "IndiGen API unreachable")
            return unavailable(SOURCE, "IndiGen API unreachable")
        crash = looks_like_server_crash(r)
        if crash:
            breaker.record_failure(_BREAKER, f"IndiGen {crash}")
            return unavailable(SOURCE, f"IndiGen {crash}")
        payload = json_body(r)
        if payload is None:
            breaker.record_failure(_BREAKER, "IndiGen returned a non-JSON body")
            return unavailable(SOURCE, "IndiGen returned a non-JSON body")
        rows = payload.get("mydata")
        if rows is None:
            breaker.record_failure(_BREAKER,
                                   "IndiGen response had no 'mydata' field")
            return unavailable(SOURCE, "IndiGen response had no 'mydata' field")
        breaker.record_success(_BREAKER)
        rows = rows[:max_records]
        cache.put(key, rows)

    if not rows:
        return absent(SOURCE, f"'{term}' not found in the IndiGen catalogue",
                      caveat=_COHORT["description"], data={"query": term})

    variants = [_summarise(rec) for rec in rows]
    freqs = [f for f in (_to_frequency(rec) for rec in rows) if f is not None]

    return SourceResult(
        source=SOURCE,
        status="ok",
        frequencies=freqs,
        caveat=_COHORT["description"],
        # Full catalogue, not a slice: the gene scan reads this. Truncation for
        # display happens at the API boundary, where it cannot corrupt analysis.
        data={"query": term, "count": len(rows), "variants": variants},
    )


# --- optional local VCF supplement -------------------------------------------

def _build_index(path: str) -> tuple[dict[str, int], int]:
    idx: dict[str, int] = {}
    lines = 0
    with open(path, encoding="utf-8", errors="ignore") as fh:
        while True:
            off = fh.tell()
            line = fh.readline()
            if not line:
                break
            if line.startswith("#"):
                continue
            lines += 1
            try:
                id_field = line.split("\t", 3)[2]
            except IndexError:
                continue
            if id_field in (".", ""):
                continue
            for rid in re.split(r"[;,]", id_field):
                rid = rid.strip()
                if rid.startswith("rs"):
                    idx.setdefault(rid, off)
    return idx, lines


def local_vcf(rsid: str, path: str | None = None) -> SourceResult:
    global _vcf_index, _vcf_index_size
    path = path or VCF_FILE_PATH
    label = "IndiGenomes local VCF"

    if not path or not os.path.exists(path):
        return unavailable(
            label, f"no local VCF configured (TS_VCF_PATH={path or 'unset'})")

    if _vcf_index is None:
        try:
            _vcf_index, _vcf_index_size = _build_index(path)
        except Exception as exc:
            return unavailable(label, f"could not read VCF: {exc}")

    if _vcf_index_size < _MIN_PLAUSIBLE_VCF_VARIANTS:
        # This is the Alu-insertion subset (~22k mobile elements), not the SNV
        # callset (~55.9M). It contains no SNPs, so a missing rsID here means
        # nothing at all -- reporting it as "absent" is a false negative.
        return unavailable(
            label,
            f"file holds only {_vcf_index_size:,} variant lines, far below the "
            f"~55.9M of the IndiGenomes SNV callset. This looks like the "
            f"Alu-insertion subset, which contains no SNPs, so rsID absence "
            f"here is not evidence. Download the SNV callset from "
            f"https://clingen.igib.res.in/indigen/",
        )

    off = _vcf_index.get(rsid)
    if off is None:
        return absent(label, f"{rsid} not in {os.path.basename(path)}")

    with open(path, encoding="utf-8", errors="ignore") as fh:
        fh.seek(off)
        parts = fh.readline().rstrip("\n").split("\t")

    info = _parse_info(parts[7]) if len(parts) > 7 else {}
    af = None
    for k in ("AF", "af", "MAF"):
        if k in info:
            try:
                af = float(str(info[k]).split(",")[0])
                break
            except ValueError:
                pass

    freqs = []
    if af is not None:
        freqs.append(Frequency(
            source="IndiGenomes VCF", population="IND",
            label=f"IndiGenomes local VCF ({_COHORT['n_genomes']:,} genomes)",
            allele=parts[4] if len(parts) > 4 else None, af=af,
            ac=int(info["AC"]) if info.get("AC", "").isdigit() else None,
            an=int(info["AN"]) if info.get("AN", "").isdigit() else None,
            scope="india", sampled_in_india=True,
        ))

    return SourceResult(
        source=label, status="ok", frequencies=freqs,
        data={"rsid": rsid, "chrom": parts[0], "pos": parts[1],
              "ref": parts[3] if len(parts) > 3 else None,
              "alt": parts[4] if len(parts) > 4 else None, "info": info},
    )


def health() -> tuple[bool, str]:
    r = request("POST", INDIGEN_QUERY_URL, json={"Name": "rs1799853"},
                headers=_HEADERS, tries=1, timeout=HEALTH_TIMEOUT)
    body = json_body(r)
    return (bool(body and body.get("mydata")), SOURCE)
