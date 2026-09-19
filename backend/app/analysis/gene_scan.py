"""Gene- and region-level scan.

A single pooled "MAF of a gene" is not a quantity -- averaging the frequencies
of 3,950 variants produces a number that describes nothing and cannot support a
transferability claim. What a researcher designing a study on a gene actually
wants is the opposite: *which variants in this gene behave differently in India
than in the European-ancestry data my tools were built on?*

So a gene query is scanned variant by variant. Each IndiGen record already
carries its own European-ancestry annotation, which means the whole comparison
costs one request instead of thousands.

The European figures here are annotations carried inside the IndiGen record
(gnomAD / 1000G), not values fetched live, and they are reported under
``af_european_annotated`` so they are never mistaken for cohort data. Any
variant that matters should be re-queried individually, which runs the full
live cross-reference.
"""

from __future__ import annotations

import math
from typing import Any

# Below this MAF a fold change is dominated by sampling noise in a 1,029-genome
# cohort: one extra carrier moves the ratio by tens of percent.
MIN_MAF_FOR_COMPARISON = 0.005
# "Common in India, effectively invisible in Europe".
ENRICHED_INDIA_MIN = 0.01
ENRICHED_EUR_MAX = 0.001
# At or below this the European frequency is a zero dressed up as a number;
# a fold change against it is arithmetic, not evidence.
NOT_OBSERVED_MAF = 1e-4

HIGH_IMPACT_CONSEQUENCES = {
    "nonsynonymous SNV", "stopgain", "stoploss", "frameshift deletion",
    "frameshift insertion", "splicing",
}


def _maf(af: float | None) -> float | None:
    if af is None:
        return None
    return min(af, 1.0 - af)


def _log2fc(a: float, b: float) -> float:
    floor = 1e-5
    return math.log2(max(a, floor) / max(b, floor))


def scan(variants: list[dict[str, Any]], *, gene: str | None = None,
         top_n: int = 15) -> dict[str, Any]:
    scored: list[dict[str, Any]] = []
    n_with_india_af = 0
    n_comparable = 0

    for v in variants:
        india = _maf(v.get("af_india"))
        if india is None:
            continue
        n_with_india_af += 1

        eur = _maf(v.get("af_european_annotated"))
        proxy = _maf(v.get("af_sas_proxy_annotated"))

        enriched = (
            india >= ENRICHED_INDIA_MIN
            and (eur is None or eur < ENRICHED_EUR_MAX)
        )

        entry = {
            "rsid": v.get("rsid") if v.get("rsid") not in (".", "") else None,
            "chrom": v.get("chrom"),
            "pos": v.get("pos"),
            "ref": v.get("ref"),
            "alt": v.get("alt"),
            "gene": v.get("gene"),
            "region": v.get("region"),
            "consequence": v.get("consequence"),
            "aa_change": v.get("aa_change"),
            "af_india": v.get("af_india"),
            "maf_india": round(india, 6),
            "maf_european_annotated": round(eur, 6) if eur is not None else None,
            "maf_sas_proxy_annotated": round(proxy, 6) if proxy is not None else None,
            "clinvar_sig": v.get("clinvar_sig"),
            "cadd_phred": v.get("cadd_phred"),
            "india_enriched": enriched,
            "protein_altering": (v.get("consequence") in HIGH_IMPACT_CONSEQUENCES
                                 or v.get("region") == "splicing"),
        }

        if eur is not None and india >= MIN_MAF_FOR_COMPARISON:
            if eur < NOT_OBSERVED_MAF:
                # Dividing by a frequency of zero (or by the floor that stands in
                # for it) yields a ratio like "1780x" that reads as a measurement.
                # It is not one: the honest statement is that the variant was
                # never observed in the European-ancestry annotation.
                entry["log2_fold_change_vs_european"] = None
                entry["fold_change_vs_european"] = None
                entry["european_status"] = "not observed in European-ancestry data"
                entry["divergence"] = 50.0
            else:
                lfc = _log2fc(india, eur)
                entry["log2_fold_change_vs_european"] = round(lfc, 3)
                entry["fold_change_vs_european"] = round(2 ** lfc, 2)
                entry["european_status"] = "observed"
                entry["divergence"] = abs(lfc)
            n_comparable += 1
        elif enriched:
            # No European frequency at all is itself the finding: the variant is
            # absent from the annotation sources, so no global tool carries it.
            entry["log2_fold_change_vs_european"] = None
            entry["fold_change_vs_european"] = None
            entry["divergence"] = 99.0
            entry["european_status"] = "absent from every annotation source"
            entry["note"] = ("no European-ancestry frequency in any annotation "
                             "source; effectively invisible to Eurocentric tools")
        else:
            entry["divergence"] = None

        scored.append(entry)

    ranked = [e for e in scored if e.get("divergence") is not None]
    ranked.sort(key=lambda e: (-e["divergence"], -e["maf_india"]))

    enriched_list = [e for e in scored if e["india_enriched"]]
    protein_altering_diverged = [
        e for e in ranked
        if e["protein_altering"] and e["divergence"] >= 1.5
    ]

    return {
        "gene": gene,
        "n_variants_in_catalogue": len(variants),
        "n_with_india_frequency": n_with_india_af,
        "n_comparable_to_european": n_comparable,
        "n_india_enriched": len(enriched_list),
        "top_divergent": ranked[:top_n],
        "india_enriched": enriched_list[:top_n],
        "protein_altering_divergent": protein_altering_diverged[:top_n],
        "thresholds": {
            "min_maf_for_comparison": MIN_MAF_FOR_COMPARISON,
            "india_enriched_min_india_maf": ENRICHED_INDIA_MIN,
            "india_enriched_max_european_maf": ENRICHED_EUR_MAX,
        },
        "caveat": (
            "European frequencies here are gnomAD/1000G annotations carried "
            "inside the IndiGen records, not values fetched live. Re-query any "
            "variant of interest by its rsID to run the full live "
            "cross-reference against GenomeIndia, gnomAD and 1000 Genomes."
        ),
    }
