"""Ensembl Variant Recoder - the canonical form of any variant notation.

A researcher types what their last paper printed. That is an rsID sometimes, and
the rest of the time it is ``NM_000769.4:c.430C>T``, ``CYP2C9:c.430C>T``,
``10-94942290-C-T``, ``NC_000010.11:g.94942290C>T`` or an SPDI. Every downstream
source here speaks exactly one of those dialects: gnomAD wants
``chrom-pos-ref-alt``, GI-DB wants a GRCh38 window, IndiGen wants an rsID or
``chr:pos:ref:alt``, PubMed wants the gene symbol and the star allele.

The Variant Recoder is the one endpoint that converts between all of them::

    GET /variant_recoder/human/{id}
    -> [ { "T": { "id": ["rs1799853", ...], "hgvsg": [...], "hgvsc": [...],
                  "spdi": [...], "vcf_string": [...] } } ]

Recoding first means a user's notation is normalised once, at the boundary, and
every source afterwards is queried with an identifier it actually understands.
Without it, a perfectly valid HGVS input reaches four sources that each fail to
parse it and the result reads as "this variant is in no database".

The response is keyed by *allele*, and a single input can recode to several --
``rs1799853`` is only C>T here, but a multi-allelic rsID returns one block per
ALT. All of them are kept; the caller picks, and the ambiguity is reported
rather than silently resolved by taking the first key.
"""

from __future__ import annotations

import re
from typing import Any

from app.config import HEALTH_TIMEOUT, VARIANT_RECODER_URL
from app.core import cache
from app.core.http import json_body, request

SOURCE = "Ensembl Variant Recoder"

_JSON = {"Content-Type": "application/json"}
_FIELDS = "id,hgvsg,hgvsc,hgvsp,spdi,vcf_string"

#: Recoder responses nest most useful identifiers in lists. Everything below
#: reads them through this so a scalar from a schema change cannot crash a query.
def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v) for v in value if v]
    return [str(value)]


_RSID_RE = re.compile(r"^rs\d+$")

#: RefSeq chromosome accession -> chromosome name. SPDI and genomic HGVS are
#: both anchored on these, and they are the only coordinate the recoder reliably
#: returns: `vcf_string` is documented but not served by every Ensembl release,
#: so relying on it alone leaves a recoded variant with no position at all.
_NC_TO_CHROM = {f"NC_{i:06d}": str(i) for i in range(1, 23)}
_NC_TO_CHROM.update({"NC_000023": "X", "NC_000024": "Y", "NC_012920": "MT"})

_SPDI_RE = re.compile(r"^([A-Za-z0-9_]+)(?:\.\d+)?:(\d+):([ACGTN]*):([ACGTN]*)$", re.I)


def _from_spdi(spdi: str) -> tuple[str, int, str, str] | None:
    """SPDI -> (chrom, 1-based pos, ref, alt), or None if not a chromosome SPDI.

    SPDI positions are 0-based; every other coordinate in this service is
    1-based, so the conversion happens here rather than at four call sites.
    LRG_ and transcript-anchored SPDIs are skipped: they are valid SPDIs on a
    different sequence, and reading their offset as a chromosome position would
    put the variant megabases from where it is.
    """
    m = _SPDI_RE.match(spdi.strip())
    if not m:
        return None
    accession, offset, ref, alt = m.groups()
    chrom = _NC_TO_CHROM.get(accession.upper())
    if chrom is None:
        return None
    return chrom, int(offset) + 1, ref.upper(), alt.upper()


class RecodedAllele:
    """One ALT allele of a recoded variant, in every notation Ensembl knows."""

    __slots__ = ("allele", "rsid", "other_ids", "hgvsg", "hgvsc", "hgvsp",
                 "spdi", "vcf_string", "chrom", "pos", "ref", "alt")

    def __init__(self, allele: str, payload: dict[str, Any]) -> None:
        self.allele = allele
        ids = _as_list(payload.get("id"))
        self.rsid = next((i for i in ids if _RSID_RE.match(i)), None)
        # COSMIC / HGMD / ClinVar accessions travel alongside the rsID. They are
        # kept because a user may have searched by one, but they are never
        # mistaken for the rsID: only an rs-prefixed identifier is one.
        self.other_ids = [i for i in ids if not _RSID_RE.match(i)]
        self.hgvsg = _as_list(payload.get("hgvsg"))
        self.hgvsc = _as_list(payload.get("hgvsc"))
        self.hgvsp = _as_list(payload.get("hgvsp"))
        self.spdi = _as_list(payload.get("spdi"))
        self.vcf_string = _as_list(payload.get("vcf_string"))

        self.chrom = self.pos = self.ref = self.alt = None
        for vcf in self.vcf_string:
            parts = vcf.split("-")
            if len(parts) == 4:
                self.chrom, raw_pos, self.ref, self.alt = parts
                try:
                    self.pos = int(raw_pos)
                except ValueError:
                    self.pos = None
                break
        if self.pos is None:
            for spdi in self.spdi:
                parsed = _from_spdi(spdi)
                if parsed:
                    self.chrom, self.pos, self.ref, self.alt = parsed
                    break
        # gnomAD is keyed on this exact shape, so synthesise it when Ensembl
        # did not return one.
        if not self.vcf_string and self.pos is not None:
            self.vcf_string = [f"{self.chrom}-{self.pos}-{self.ref}-{self.alt}"]

    def as_dict(self) -> dict[str, Any]:
        return {
            "allele": self.allele,
            "rsid": self.rsid,
            "other_ids": self.other_ids,
            "hgvsg": self.hgvsg[:5],
            "hgvsc": self.hgvsc[:5],
            "hgvsp": self.hgvsp[:5],
            "spdi": self.spdi[:5],
            "vcf_string": self.vcf_string,
            "chrom": self.chrom,
            "pos": self.pos,
            "ref": self.ref,
            "alt": self.alt,
        }


def recode(term: str) -> tuple[list[RecodedAllele], str | None, list[str]]:
    """(alleles, error, warnings). `alleles` and `error` are mutually exclusive.

    An error string means the recoder could not answer -- which is *not* a
    statement that the variant does not exist. The caller keeps the user's
    original notation and carries on with whatever sources can take it.

    `warnings` are Ensembl's own, and the one that matters says a gene-relative
    HGVS reference ("CYP2C9:c.430C>T") may resolve to several transcripts. That
    is exactly the case where a silent pick of the first answer would quietly
    change which variant the whole report is about, so it is passed up.
    """
    term = term.strip()
    if not term:
        return [], "empty query", []

    key = f"recoder_{term}"
    payload = cache.get(key)

    if payload is None:
        r = request("GET", f"{VARIANT_RECODER_URL}/{term}",
                    params={"fields": _FIELDS}, headers=_JSON, tries=2)
        if r is not None and r.status_code in (400, 404):
            # The recoder says "unknown notation". That is a fact about the
            # string, not about the genome, and it is worded that way.
            detail = ""
            body = json_body(r)
            if isinstance(body, dict):
                detail = str(body.get("error") or "")[:200]
            return [], (f"Ensembl could not parse '{term}' as a variant"
                        + (f": {detail}" if detail else "")), []
        payload = json_body(r)
        if payload is None:
            return [], "Ensembl Variant Recoder unreachable or returned non-JSON", []
        cache.put(key, payload)

    if not isinstance(payload, list) or not payload:
        return [], "Ensembl Variant Recoder returned an empty result", []

    alleles: list[RecodedAllele] = []
    warnings: list[str] = []
    for entry in payload:
        if not isinstance(entry, dict):
            continue
        for allele, block in entry.items():
            if allele == "warnings":
                warnings.extend(_as_list(block))
                continue
            # "input" and "id" sit beside the allele keys at the same level.
            if not isinstance(block, dict) or allele in ("input", "id"):
                continue
            alleles.append(RecodedAllele(allele, block))

    if not alleles:
        return [], "Ensembl Variant Recoder returned no recodable allele", warnings
    return alleles, None, warnings


def health() -> tuple[bool, str]:
    r = request("GET", f"{VARIANT_RECODER_URL}/rs1799853",
                params={"fields": "id"}, headers=_JSON, tries=1,
                timeout=HEALTH_TIMEOUT)
    return (bool(json_body(r)), SOURCE)
