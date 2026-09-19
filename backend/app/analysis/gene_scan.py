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

# A variant is ranked only when it reaches this MAF in India or in Europe.
# Below it, a 1,029-genome cohort holds a handful of alleles and one extra
# carrier moves the ratio by tens of percent.
MIN_MAF_FOR_COMPARISON = 0.005
# "Common in India, effectively invisible in Europe".
ENRICHED_INDIA_MIN = 0.01
ENRICHED_EUR_MAX = 0.001
# At or below this the European frequency is a zero dressed up as a number;
# a fold change against it is arithmetic, not evidence.
NOT_OBSERVED_MAF = 1e-4
# A gap this wide (two percentage points) is notable on its own; a narrower
# one is notable only when the ratio is large as well.
NOTABLE_ABS_DIFF = 0.02
NOTABLE_LOG2FC = 1.5

HIGH_IMPACT_CONSEQUENCES = {
    "nonsynonymous SNV", "stopgain", "stoploss", "frameshift deletion",
    "frameshift insertion", "splicing",
}

#: ANNOVAR calls a variant "intergenic" when it lies between two genes. An
#: IndiGen gene query returns that flank too -- for CYP2C19 half the records sit
#: between CYP2C19 and CYP2C9 -- so they are counted, but never ranked as
#: variants *of* the gene.
OUTSIDE_GENE_REGIONS = {"intergenic"}

#: ClinVar values that make no statement about the variant.
_UNINFORMATIVE_CLINVAR = {"not_provided", "other", "uncertain_significance"}

#: Common variants whose India and Europe frequencies both agree within this
#: are reported as one row. Across a gene, frequencies that match this closely
#: in two populations at once almost always mean one haplotype -- CYP2C19*2
#: carries forty variants along at 37% vs 15% -- and listing each of them
#: repeats one finding forty times. Two points, not one: the European figure
#: falls back across gnomAD exomes, gnomAD genomes and 1000 Genomes from record
#: to record, so members of one haplotype differ by about a point.
HAPLOTYPE_AF_TOLERANCE = 0.02
HAPLOTYPE_MIN_MAF = 0.05

#: India-sampled vs South Asian diaspora. The two are not the same population,
#: but for a common variant they rarely sit threefold and ten points apart; when
#: they do, a calling artefact in one record is likelier than biology. Such a
#: row is still shown, with the disagreement stated, but never made the lead.
DIASPORA_CHECK_ABS = 0.10
DIASPORA_CHECK_FOLD = 3.0


def diaspora_check(india_af: float, proxy_af: float | None,
                   source: str = "South Asian diaspora") -> str | None:
    """A warning when India-sampled and diaspora figures disagree implausibly.

    The two are not the same population, but for a common variant they rarely
    sit threefold and ten points apart; when they do, a calling artefact in one
    record is likelier than biology. Returns None when they agree well enough
    to say nothing.
    """
    if proxy_af is None:
        return None
    if abs(india_af - proxy_af) < DIASPORA_CHECK_ABS:
        return None
    if max(map(abs, log2_fold_changes(india_af, proxy_af))) \
            < math.log2(DIASPORA_CHECK_FOLD):
        return None
    return (f"India-sampled {india_af:.1%} vs {source} {proxy_af:.1%}, "
            f"verify before relying on it")


def _maf(af: float | None) -> float | None:
    if af is None:
        return None
    return min(af, 1.0 - af)


def _log2fc(a: float, b: float) -> float:
    floor = 1e-5
    return math.log2(max(a, floor) / max(b, floor))


def log2_fold_changes(a: float, b: float) -> tuple[float, float]:
    """log2 ratio of the ALT frequencies, and of the complementary (REF)
    frequencies. Near fixation a ratio of the common allele hides the
    difference: 88.9% vs 93.7% is 0.95x, but the other allele is 11.1% vs 6.3%,
    1.76x. A difference is only 'small' when both ratios are."""
    return _log2fc(a, b), _log2fc(1.0 - a, 1.0 - b)


#: ClinVar verdicts that close the question rather than raise one.
_CLINVAR_BENIGN = {"benign", "likely benign"}


def _in_transcript(region: Any) -> bool:
    """Exonic, splice-site or UTR -- not intronic, flanking or intergenic."""
    r = str(region or "")
    return any(k in r for k in ("exonic", "splicing", "UTR"))


def _informativeness(e: dict[str, Any]) -> tuple[int, int, int, int]:
    """How much a variant says on its own, to pick one row for a haplotype."""
    clinvar = {c.strip().lower() for c in str(e.get("clinvar") or "").split(",")
               if c.strip()}
    return (int(bool(clinvar - _CLINVAR_BENIGN)),
            int(bool(e.get("protein_altering"))),
            int(_in_transcript(e.get("region"))),
            int(bool(e.get("rsid"))))


def _annotated(e: dict[str, Any]) -> bool:
    """A non-benign ClinVar statement, protein-altering, or exonic/splice/UTR."""
    return any(_informativeness(e)[:3])


def _is_snv(e: dict[str, Any]) -> bool:
    """IndiGen writes indels ANNOVAR-style ('-'), which neither Ensembl nor
    gnomAD can match, so only an SNV can be cross-referenced live."""
    ref, alt = str(e.get("ref") or ""), str(e.get("alt") or "")
    return len(ref) == 1 and len(alt) == 1 and "-" not in (ref, alt)


def _collapse_haplotypes(ranked: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per block of common variants with matching frequencies.

    The row kept is the most informative member (ClinVar, then protein-altering,
    then exonic/UTR, then any rsID), and it lists the others it stands for.
    Rare variants are never merged: two 1% variants agreeing is coincidence,
    not linkage.
    """
    blocks: list[list[dict[str, Any]]] = []
    for e in ranked:
        common = e["maf_india"] >= HAPLOTYPE_MIN_MAF
        for block in blocks if common else []:
            head = block[0]
            if (head["maf_india"] >= HAPLOTYPE_MIN_MAF
                    and abs(e["af_india"] - head["af_india"]) <= HAPLOTYPE_AF_TOLERANCE
                    and abs(e["af_european_annotated"]
                            - head["af_european_annotated"]) <= HAPLOTYPE_AF_TOLERANCE):
                block.append(e)
                break
        else:
            blocks.append([e])

    out: list[dict[str, Any]] = []
    for block in blocks:
        rep = max(block, key=_informativeness)  # max() keeps the first on ties
        rep = {**rep, "linked_variants": [
            v.get("rsid") or f"{v.get('chrom')}:{v.get('pos')}"
            for v in block if v is not rep]}
        out.append(rep)
    out.sort(key=lambda e: (-e["divergence"], -e["maf_india"]))
    return out


def clinvar_label(sig: Any) -> str | None:
    """'drug_response' -> 'drug response'; None when ClinVar says nothing."""
    if not sig:
        return None
    parts = [p for p in str(sig).replace("/", "|").split("|")
             if p and p.lower() not in _UNINFORMATIVE_CLINVAR]
    return ", ".join(dict.fromkeys(p.replace("_", " ") for p in parts)) or None


def scan(variants: list[dict[str, Any]], *, gene: str | None = None,
         top_n: int = 15) -> dict[str, Any]:
    """Rank a gene's catalogued variants by how far India sits from Europe.

    Both frequencies describe the *same* ALT allele -- the European figure is
    the annotation inside that very IndiGen record -- so they are compared
    directly rather than folded to MAF. Folding would hide a real gap wherever
    the allele is the major one in one population and the minor one in the
    other.

    The ranking is the absolute difference in allele frequency. A ratio ranks
    rare noise first: 0.6% against 0.02% is "30x" while CYP2C19*2's 37% against
    15% is "2.5x", yet the second is the one that changes how a
    European-calibrated model treats an Indian patient.
    """
    scored: list[dict[str, Any]] = []
    n_with_india_af = 0
    n_comparable = 0
    n_outside_gene = 0

    for v in variants:
        india_af = v.get("af_india")
        if india_af is None:
            continue
        india = min(india_af, 1.0 - india_af)
        n_with_india_af += 1

        eur_af = v.get("af_european_annotated")
        eur = _maf(eur_af)
        proxy = _maf(v.get("af_sas_proxy_annotated"))

        enriched = (
            india >= ENRICHED_INDIA_MIN
            and (eur is None or eur < ENRICHED_EUR_MAX)
        )
        in_gene = v.get("region") not in OUTSIDE_GENE_REGIONS
        if not in_gene:
            n_outside_gene += 1

        entry: dict[str, Any] = {
            "rsid": v.get("rsid") if v.get("rsid") not in (".", "") else None,
            "chrom": v.get("chrom"),
            "pos": v.get("pos"),
            "ref": v.get("ref"),
            "alt": v.get("alt"),
            "gene": v.get("gene"),
            "region": v.get("region"),
            "consequence": v.get("consequence"),
            "aa_change": v.get("aa_change"),
            "af_india": india_af,
            "ac_india": v.get("ac"),
            "an_india": v.get("an"),
            "af_european_annotated": eur_af,
            "maf_india": round(india, 6),
            "maf_european_annotated": round(eur, 6) if eur is not None else None,
            "maf_sas_proxy_annotated": round(proxy, 6) if proxy is not None else None,
            "clinvar_sig": v.get("clinvar_sig"),
            "clinvar": clinvar_label(v.get("clinvar_sig")),
            "cadd_phred": v.get("cadd_phred"),
            "in_gene": in_gene,
            "india_enriched": enriched,
            "protein_altering": (v.get("consequence") in HIGH_IMPACT_CONSEQUENCES
                                 or v.get("region") == "splicing"),
            "abs_difference": None,
            "divergence": None,
            "notable": False,
        }

        check = diaspora_check(india_af, v.get("af_sas_proxy_annotated"))
        if check:
            entry["diaspora_check"] = check

        if eur_af is not None and eur is not None \
                and max(india, eur) >= MIN_MAF_FOR_COMPARISON:
            diff = abs(india_af - eur_af)
            entry["abs_difference"] = round(diff, 6)
            entry["divergence"] = diff
            if eur < NOT_OBSERVED_MAF:
                # Dividing by a frequency of zero (or by the floor that stands in
                # for it) yields a ratio like "1780x" that reads as a measurement.
                # It is not one: the honest statement is that the variant was
                # never observed in the European-ancestry annotation.
                entry["log2_fold_change_vs_european"] = None
                entry["fold_change_vs_european"] = None
                entry["european_status"] = "not observed in European-ancestry data"
                entry["notable"] = india >= MIN_MAF_FOR_COMPARISON
            else:
                lfc, lfc_ref = log2_fold_changes(india_af, eur_af)
                entry["log2_fold_change_vs_european"] = round(lfc, 3)
                entry["fold_change_vs_european"] = round(2 ** lfc, 2)
                entry["european_status"] = "observed"
                entry["notable"] = (diff >= NOTABLE_ABS_DIFF
                                    or max(abs(lfc), abs(lfc_ref)) >= NOTABLE_LOG2FC)
            n_comparable += 1
        elif enriched:
            # No European frequency at all is itself the finding: the variant is
            # absent from the annotation sources, so no global tool carries it.
            entry["log2_fold_change_vs_european"] = None
            entry["fold_change_vs_european"] = None
            entry["european_status"] = "absent from every annotation source"
            entry["note"] = ("no European-ancestry frequency in any annotation "
                             "source; effectively invisible to Eurocentric tools")

        scored.append(entry)

    ranked = [e for e in scored if e["divergence"] is not None and e["in_gene"]]
    ranked.sort(key=lambda e: (-e["divergence"], -e["maf_india"]))
    n_ranked = len(ranked)
    ranked = _collapse_haplotypes(ranked)

    enriched_list = [e for e in scored if e["india_enriched"] and e["in_gene"]]
    enriched_list.sort(key=lambda e: -e["maf_india"])
    protein_altering_diverged = [
        e for e in ranked if e["protein_altering"] and e["notable"]
    ]
    # The lead is what a reader sees first, so it is the widest notable gap
    # among variants that mean something on their own -- ClinVar, coding, UTR.
    # An anonymous intronic variant leads only when no annotated one diverges.
    # It needs an rsID, so it can be cross-referenced live.
    candidates = [e for e in ranked
                  if e["rsid"] and _is_snv(e) and not e.get("diaspora_check")]
    lead = next((e for e in candidates if e["notable"] and _annotated(e)), None)
    lead_basis = "annotated"
    if lead is None:
        lead = next(iter(candidates), None)
        lead_basis = "overall"

    return {
        "gene": gene,
        "n_variants_in_catalogue": len(variants),
        "n_with_india_frequency": n_with_india_af,
        "n_outside_gene": n_outside_gene,
        "n_comparable_to_european": n_comparable,
        # Comparable *and* inside the gene: the pool the ranking draws from.
        "n_ranked": n_ranked,
        "n_india_enriched": len(enriched_list),
        "lead_variant": lead,
        "lead_basis": lead_basis,
        "top_divergent": ranked[:top_n],
        "india_enriched": enriched_list[:top_n],
        "protein_altering_divergent": protein_altering_diverged[:top_n],
        "thresholds": {
            "ranking": ("absolute difference in ALT allele frequency, India vs "
                        "the European-ancestry annotation"),
            "min_maf_for_comparison": MIN_MAF_FOR_COMPARISON,
            "india_enriched_min_india_maf": ENRICHED_INDIA_MIN,
            "india_enriched_max_european_maf": ENRICHED_EUR_MAX,
            "notable_abs_difference": NOTABLE_ABS_DIFF,
            "notable_abs_log2_fold_change": NOTABLE_LOG2FC,
        },
        "caveat": (
            "The European column starts as the gnomAD/1000G annotation carried "
            "inside each IndiGen record. The ranked rows are then cross-"
            "referenced live against 1000 Genomes through the Ensembl REST API, "
            "and a row that carries a live figure says so. Re-query any variant "
            "by its rsID for the full per-variant comparison."
        ),
    }
