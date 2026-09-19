"""Source 6 - CSIR IndiGen mobile-element callset (the local ``CSIR data.vcf``).

What this file actually is
--------------------------
A PLINK-exported VCF of **21,981 Alu insertions genotyped across 1,021 IndiGen
samples**. Three properties decide how it may be used:

  1. It contains no SNVs. Every ALT is ``<INS:ME:ALU>``. Asking it about an rsID
     is asking a question it structurally cannot answer, so an rsID query
     returns ``n/a`` -- never ``absent``. The existing ``indigen.local_vcf``
     guard already refuses this file for exactly that reason; this module is the
     other half of that decision, using the file for what it *can* answer.

  2. It carries **no ``AF`` in INFO**. The INFO column holds MEI caller
     diagnostics (``TSD``, ``MEINFO``, ``SVLEN``, ``ASSESS``) and nothing about
     cohort frequency. The frequency therefore has to be computed from the 1,021
     genotype columns directly -- which is the point: it is a genuine
     India-sampled allele frequency, derived from Indian genotypes, for variants
     no global panel reports at all.

  3. It has no rsIDs. The ID column is ``ALU_IndiGen_ALU_n``. So it is queried
     the only way it can be: by genomic window.

Why it earns its place
----------------------
Mobile-element insertions are the sharpest possible case of the representation
gap this service exists to measure. They are largely absent from the SNV-centric
panels that PRS and imputation are built on, so for these variants the question
is not "does the European frequency transfer?" but "does any global tool know
this variant exists?". Usually it does not.

``AN`` is counted from genotypes, so a no-call (``./.``) lowers ``AN`` rather
than silently counting as reference -- the difference between a real frequency
and one deflated by missingness.
"""

from __future__ import annotations

import json
import os
import time
from bisect import bisect_left, bisect_right
from typing import Any

from app.config import COHORTS, CSIR_INDEX_PATH, CSIR_POSITION_SLOP_BP, CSIR_VCF_PATH
from app.sources.base import (
    Frequency,
    SourceResult,
    absent,
    not_applicable,
    ok,
    unavailable,
)

SOURCE = "CSIR IndiGen mobile elements"
_COHORT = COHORTS["csir_alu"]

#: Bumped whenever the parsed record shape changes, so a stale on-disk index
#: from an older build is rebuilt instead of being read with the wrong fields.
_INDEX_VERSION = 3

#: Caps the payload for a whole-gene window; the counts alongside it are exact.
MAX_RECORDS_RETURNED = 500

_index: dict[str, Any] | None = None
_load_error: str | None = None


# --- parsing -----------------------------------------------------------------

def _parse_info(info: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in (info or "").split(";"):
        if "=" in item:
            k, v = item.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def _count_genotypes(fields: list[str]) -> tuple[int, int, int, int]:
    """(ac, an, n_hom_alt, n_no_call) over the sample columns.

    A no-call must not be read as a reference call. Treating ``./.`` as ``0/0``
    inflates AN by every uncalled sample and deflates AF by the same factor,
    which for a low-coverage MEI callset is not a rounding error.
    """
    ac = an = hom = nocall = 0
    for raw in fields:
        gt = raw.split(":", 1)[0].replace("|", "/")
        if "." in gt:
            nocall += 1
            continue
        alleles = gt.split("/")
        an += len(alleles)
        alt = sum(1 for a in alleles if a not in ("0", ""))
        ac += alt
        if alt and alt == len(alleles):
            hom += 1
    return ac, an, hom, nocall


def _clean(value: str | None) -> str | None:
    """The MEI caller writes the literal string 'null' for "no value". Left
    as-is it reads as real content in a report column."""
    return None if value in (None, "", "null") else value


def _build_index(path: str) -> dict[str, Any]:
    """One pass over the VCF -> per-chromosome position-sorted records."""
    by_chrom: dict[str, list[dict[str, Any]]] = {}
    n_samples = 0
    n_lines = 0

    with open(path, encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            if line.startswith("##"):
                continue
            fields = line.rstrip("\n").split("\t")
            if line.startswith("#CHROM"):
                n_samples = max(0, len(fields) - 9)
                continue
            if len(fields) < 9:
                continue

            n_lines += 1
            ac, an, hom, nocall = _count_genotypes(fields[9:])
            info = _parse_info(fields[7])
            chrom = fields[0].removeprefix("chr").upper()
            # MEINFO is "family,start,end,strand"; the family (AluYa5, AluYb8)
            # is the part a reader needs, and the rest repeats SVLEN.
            family = (info.get("MEINFO", "").split(",") or [""])[0] or None
            raw_svlen = info.get("SVLEN", "")
            svlen = int(raw_svlen) if raw_svlen.lstrip("-").isdigit() else None
            internal = info.get("INTERNAL", "")
            gene_acc, gene_region = (internal.split(",", 1) + [""])[:2]

            try:
                pos = int(fields[1])
            except ValueError:
                continue

            by_chrom.setdefault(chrom, []).append({
                "id": fields[2],
                "chrom": chrom,
                "pos": pos,
                "ref": fields[3],
                "alt": fields[4],
                "filter": fields[6],
                "ac": ac,
                "an": an,
                "af": (ac / an) if an else None,
                "n_hom_alt": hom,
                "n_no_call": nocall,
                "me_family": family,
                "sv_length": svlen,
                "target_site_duplication": _clean(info.get("TSD")),
                "refseq_accession": _clean(gene_acc),
                "genic_context": _clean(gene_region),
            })

    for records in by_chrom.values():
        records.sort(key=lambda r: r["pos"])

    return {
        "version": _INDEX_VERSION,
        "source_file": os.path.basename(path),
        "source_mtime": os.path.getmtime(path),
        "source_size": os.path.getsize(path),
        "n_samples": n_samples,
        "n_variants": n_lines,
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "by_chrom": by_chrom,
    }


def _load(path: str | None = None) -> dict[str, Any] | None:
    """The parsed callset, built once per process and cached on disk."""
    global _index, _load_error
    if _index is not None:
        return _index
    if _load_error is not None:
        return None

    path = path or CSIR_VCF_PATH
    if not path or not os.path.exists(path):
        _load_error = (f"no CSIR callset at {path or '(unset)'}; set "
                       f"TS_CSIR_VCF_PATH to the IndiGen mobile-element VCF")
        return None

    try:
        mtime, size = os.path.getmtime(path), os.path.getsize(path)
        if CSIR_INDEX_PATH.exists():
            cached = json.loads(CSIR_INDEX_PATH.read_text(encoding="utf-8"))
            # A re-downloaded or replaced VCF must not be served from an index
            # built against the old one. The size is checked alongside the
            # mtime because a file rewritten inside one filesystem timestamp
            # tick keeps its mtime, and the stale index then answers for a file
            # that is no longer there.
            if (cached.get("version") == _INDEX_VERSION
                    and cached.get("source_mtime") == mtime
                    and cached.get("source_size") == size):
                _index = cached
                return _index

        _index = _build_index(path)
        try:
            CSIR_INDEX_PATH.write_text(json.dumps(_index), encoding="utf-8")
        except OSError:
            pass  # an unwritable cache costs startup time, not correctness
        return _index
    except Exception as exc:
        _load_error = f"could not read the CSIR callset: {type(exc).__name__}: {exc}"
        return None


def _records_in(chrom: str, start: int, end: int) -> list[dict[str, Any]]:
    index = _load()
    if index is None:
        return []
    records: list[dict[str, Any]] = index["by_chrom"].get(
        str(chrom).removeprefix("chr").upper(), [])
    positions = [r["pos"] for r in records]
    return records[bisect_left(positions, start):bisect_right(positions, end)]


# --- presentation ------------------------------------------------------------

def _to_frequency(rec: dict[str, Any]) -> Frequency | None:
    if rec["af"] is None:
        return None
    return Frequency(
        source="CSIR IndiGen MEI",
        population="IND",
        label=f"CSIR IndiGen mobile elements ({rec['an'] // 2:,} genotyped genomes)",
        allele=rec["alt"],
        af=rec["af"],
        ac=rec["ac"],
        an=rec["an"],
        scope="india",
        sampled_in_india=True,
    )


def _result(records: list[dict[str, Any]], query: str,
            extra: dict[str, Any] | None = None) -> SourceResult:
    index = _load()
    if index is None:
        return unavailable(SOURCE, _load_error or "callset unavailable")

    if not records:
        return absent(
            SOURCE,
            f"no Alu insertion catalogued in {query}. This callset covers "
            f"mobile elements only, so this is evidence about Alu insertions "
            f"and about nothing else.",
            caveat=_COHORT["description"],
            data={"query": query, "count": 0, **(extra or {})},
        )

    ranked = sorted(records, key=lambda r: (r["af"] or 0), reverse=True)
    return ok(
        SOURCE,
        frequencies=[f for f in (_to_frequency(r) for r in ranked) if f],
        caveat=_COHORT["description"],
        data={
            "query": query,
            "count": len(records),
            "n_pass_filter": sum(1 for r in records if r["filter"] == "PASS"),
            "cohort_samples": index["n_samples"],
            "variants": ranked[:MAX_RECORDS_RETURNED],
            "variants_truncated": len(records) > MAX_RECORDS_RETURNED,
            "families": sorted({r["me_family"] for r in records if r["me_family"]}),
            **(extra or {}),
        },
    )


# --- the query surface -------------------------------------------------------

def by_region(chrom: str | None, start: int | None, end: int | None) -> SourceResult:
    if not chrom or start is None or end is None:
        return not_applicable(SOURCE, "no GRCh38 window was resolved for this query")
    if _load() is None:
        return unavailable(SOURCE, _load_error or "callset unavailable")
    region = f"chr{str(chrom).removeprefix('chr')}:{start}-{end}"
    return _result(_records_in(chrom, start, end), region)


def by_position(chrom: str | None, pos: int | None,
                slop: int = CSIR_POSITION_SLOP_BP) -> SourceResult:
    """A point lookup, widened by ``slop`` bp.

    Mobile-element breakpoints are called to within tens of bases, so an exact
    coordinate match would miss a real insertion at the queried site.
    """
    if not chrom or pos is None:
        return not_applicable(SOURCE, "no GRCh38 coordinate was resolved")
    if _load() is None:
        return unavailable(SOURCE, _load_error or "callset unavailable")
    records = _records_in(chrom, pos - slop, pos + slop)
    result = _result(records, f"chr{chrom}:{pos} +/-{slop}bp",
                     extra={"search_window_bp": slop})
    if result.status == "absent":
        result.reason = (
            f"no Alu insertion within {slop} bp of chr{chrom}:{pos}. This "
            f"callset holds mobile elements only and can say nothing about an "
            f"SNV at this position."
        )
    return result


def for_variant(chrom: str | None, pos: int | None) -> SourceResult:
    """The right answer for a *variant* query: usually 'not applicable'.

    An SNV is not in a mobile-element callset and never will be, so reporting
    ``absent`` here would add a false India-sampled absence to the coverage
    roll-up. The insertion neighbourhood is still worth reporting -- a common
    Alu insertion beside the queried site is a real confounder for imputation --
    so a hit is returned as ``ok`` and a miss as ``n/a``.
    """
    if not chrom or pos is None:
        return not_applicable(SOURCE, "no GRCh38 coordinate was resolved")
    if _load() is None:
        return unavailable(SOURCE, _load_error or "callset unavailable")

    records = _records_in(chrom, pos - CSIR_POSITION_SLOP_BP,
                          pos + CSIR_POSITION_SLOP_BP)
    if not records:
        return not_applicable(
            SOURCE,
            f"an Alu-insertion callset cannot hold an SNV; no mobile element "
            f"is catalogued within {CSIR_POSITION_SLOP_BP} bp of chr{chrom}:{pos} "
            f"either, so this source has nothing to say about this query",
        )
    result = _result(records, f"chr{chrom}:{pos} +/-{CSIR_POSITION_SLOP_BP}bp")
    # These insertions are *different variants* that happen to sit nearby. Their
    # frequencies must not reach the comparison table: pooled into the
    # India-sampled MAF they would silently replace the queried SNV's Indian
    # frequency with an unrelated Alu insertion's. They stay in `data`, where
    # they are useful context, and out of `frequencies`, which is the input to
    # the transferability assessment.
    result.frequencies = []
    result.data["neighbouring_insertions_not_pooled"] = True
    result.caveat = (
        f"{_COHORT['description']} These are Alu insertions *near* the queried "
        f"position, not the queried variant itself, so their frequencies are "
        f"reported here but excluded from the allele-frequency comparison."
    )
    return result


def summary() -> dict[str, Any]:
    """Cohort-level description, for /api/cohorts and the report's methods."""
    index = _load()
    if index is None:
        return {"available": False, "reason": _load_error}
    polymorphic = sum(
        1 for records in index["by_chrom"].values() for r in records
        if (r["af"] or 0) >= 0.01
    )
    return {
        "available": True,
        "source_file": index["source_file"],
        "n_variants": index["n_variants"],
        "n_samples": index["n_samples"],
        "n_common_in_india": polymorphic,
        "common_threshold_af": 0.01,
        "chromosomes": sorted(index["by_chrom"]),
        "variant_class": "Alu mobile-element insertion (<INS:ME:ALU>)",
        "assembly": _COHORT["assembly"],
        "frequency_derivation": (
            "Allele frequencies are computed from the genotype columns; the "
            "callset carries no INFO/AF. No-calls lower AN rather than counting "
            "as reference."
        ),
        "caveat": _COHORT["description"],
    }


def health() -> tuple[bool, str]:
    index = _load()
    if index is None:
        return (False, f"{SOURCE} - {_load_error}")
    return (True, f"{SOURCE} ({index['n_variants']:,} insertions, "
                  f"{index['n_samples']:,} samples)")
