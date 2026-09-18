"""The comparison layer.

    ComparisonEngine
    ├── allele-frequency comparison
    ├── population comparison
    ├── coverage / data-availability comparison
    └── evidence assessment

Everything here is derived arithmetic and plain-language description of numbers
the providers supplied. If a side is missing, the engine says so; it never
substitutes one population's frequency for another's.
"""

from __future__ import annotations

from typing import Literal

from app.schemas import (
    AlleleFrequencyDelta,
    ComparisonResult,
    CoverageComparison,
    EvidenceAssessment,
    EvidenceItem,
    GenomicIdentity,
    PopulationEvidence,
)

#: Below this absolute difference in allele frequency we describe the two
#: populations as "similar" rather than implying a meaningful divergence.
SIMILARITY_THRESHOLD = 0.05
#: Above this we call the difference notable in the summary text.
NOTABLE_THRESHOLD = 0.10


def _first_usable(evidence: list[PopulationEvidence]) -> PopulationEvidence | None:
    return next((e for e in evidence if e.status == "ok" and e.frequencies), None)


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def compare_allele_frequencies(
    indian: PopulationEvidence | None, global_: PopulationEvidence | None
) -> list[AlleleFrequencyDelta]:
    indian_map = {f.allele: f.frequency for f in (indian.frequencies if indian else [])}
    global_map = {f.allele: f.frequency for f in (global_.frequencies if global_ else [])}

    deltas: list[AlleleFrequencyDelta] = []
    for allele in sorted(set(indian_map) | set(global_map)):
        i, g = indian_map.get(allele), global_map.get(allele)
        direction: Literal[
            "higher_in_indian", "higher_in_global", "similar", "unknown"
        ] = "unknown"
        difference: float | None = None
        fold: float | None = None

        if i is not None and g is not None:
            # Round away float noise: without this 0.8-0.6 and 0.4-0.2 differ in
            # the 17th decimal and the summary picks an arbitrary allele.
            difference = round(abs(i - g), 6)
            fold = i / g if g else None
            if difference < SIMILARITY_THRESHOLD:
                direction = "similar"
            else:
                direction = "higher_in_indian" if i > g else "higher_in_global"

        deltas.append(
            AlleleFrequencyDelta(
                allele=allele,
                indian_frequency=i,
                global_frequency=g,
                absolute_difference=difference,
                fold_change=fold,
                direction=direction,
            )
        )
    return deltas


def _coverage(
    indian: list[PopulationEvidence], global_: list[PopulationEvidence]
) -> CoverageComparison:
    indian_ok = _first_usable(indian)
    global_ok = _first_usable(global_)
    notes: list[str] = []

    for label, usable, evidence in (
        ("Indian", indian_ok, indian),
        ("Global reference", global_ok, global_),
    ):
        if usable is not None:
            continue
        reasons = {e.message for e in evidence if e.message} or {
            "No provider is registered for this population scope."
        }
        notes.extend(f"{label}: {reason}" for reason in sorted(reasons))

    return CoverageComparison(
        indian_data_available=indian_ok is not None,
        global_data_available=global_ok is not None,
        comparable=indian_ok is not None and global_ok is not None,
        notes=notes,
    )


def _assess(
    coverage: CoverageComparison,
    indian: PopulationEvidence | None,
    global_: PopulationEvidence | None,
) -> EvidenceAssessment:
    if not coverage.comparable:
        return EvidenceAssessment(
            confidence="unknown",
            rationale=[
                "A confidence level needs evidence from both populations; at "
                "least one side is missing."
            ],
        )

    rationale: list[str] = []
    confidence: Literal["low", "moderate", "high"]
    sizes = [e.sample_size for e in (indian, global_) if e and e.sample_size]
    smallest = min(sizes) if len(sizes) == 2 else None

    if smallest is None:
        confidence = "low"
        rationale.append(
            "At least one provider did not report a sample size, so the "
            "precision of its frequencies cannot be judged."
        )
    elif smallest < 500:
        confidence = "low"
        rationale.append(
            f"The smaller cohort has {smallest} samples; frequency estimates "
            "from cohorts this size carry wide uncertainty."
        )
    elif smallest < 5000:
        confidence = "moderate"
        rationale.append(f"Both cohorts report at least {smallest} samples.")
    else:
        confidence = "high"
        rationale.append(f"Both cohorts report at least {smallest} samples.")

    rationale.append(
        "Aggregate frequencies describe a population, not an individual, and "
        "Indian population structure is not captured by a single aggregate."
    )
    return EvidenceAssessment(confidence=confidence, rationale=rationale)


def _summarise(
    coverage: CoverageComparison, deltas: list[AlleleFrequencyDelta]
) -> str:
    if not coverage.comparable:
        missing = []
        if not coverage.indian_data_available:
            missing.append("Indian population evidence")
        if not coverage.global_data_available:
            missing.append("global reference evidence")
        return (
            f"No comparison could be made because {' and '.join(missing)} "
            "is unavailable. See the limitations below."
        )

    notable = [
        d
        for d in deltas
        if d.absolute_difference is not None
        and d.absolute_difference >= NOTABLE_THRESHOLD
    ]
    if not notable:
        return (
            "Indian and global reference allele frequencies are closely "
            "aligned for this query — no difference reached "
            f"{_pct(NOTABLE_THRESHOLD)}."
        )

    # With two alleles the differences are always equal, so ties are the norm.
    # Break them toward the allele enriched in the Indian population — that is
    # the direction the representation story is about.
    biggest = max(
        notable,
        key=lambda d: (d.absolute_difference or 0, d.direction == "higher_in_indian"),
    )
    higher = "Indian" if biggest.direction == "higher_in_indian" else "global reference"
    return (
        f"The '{biggest.allele}' allele is more common in the {higher} "
        f"population: {_pct(biggest.indian_frequency or 0)} in the Indian data "
        f"versus {_pct(biggest.global_frequency or 0)} globally, a difference "
        f"of {_pct(biggest.absolute_difference or 0)}. Treating the global "
        "figure as representative would misstate how common this allele is in "
        "the Indian population."
    )


def run_comparison(
    indian: list[PopulationEvidence], global_: list[PopulationEvidence]
) -> ComparisonResult:
    indian_ok, global_ok = _first_usable(indian), _first_usable(global_)
    coverage = _coverage(indian, global_)
    # A one-sided list of frequencies is not a comparison; withhold it rather
    # than let the UI render half a chart as if it were one.
    deltas = (
        compare_allele_frequencies(indian_ok, global_ok) if coverage.comparable else []
    )
    return ComparisonResult(
        status="ok" if coverage.comparable else "no_data",
        summary=_summarise(coverage, deltas),
        allele_frequency_deltas=deltas,
        coverage=coverage,
        evidence_assessment=_assess(coverage, indian_ok, global_ok),
    )


def build_evidence(
    identity: GenomicIdentity, comparison: ComparisonResult
) -> list[EvidenceItem]:
    """Research interpretation — what a researcher could do with this result."""
    label = identity.gene_symbol or identity.rsid or identity.resolved_query

    if not comparison.coverage.comparable:
        return [
            EvidenceItem(
                kind="caveat",
                statement=(
                    f"BharatGenome cannot yet characterise {label} because no "
                    "configured provider returned evidence for both "
                    "populations. Absence of a comparison is not evidence that "
                    "the populations are alike."
                ),
                derived_from=["comparison.coverage"],
            )
        ]

    items = [
        EvidenceItem(
            kind="observation",
            statement=comparison.summary,
            derived_from=["comparison.allele_frequency_deltas"],
        ),
        EvidenceItem(
            kind="caveat",
            statement=(
                "Aggregate Indian frequencies average over highly structured "
                "sub-populations; a single Indian figure can hide substantial "
                "regional variation."
            ),
            derived_from=["methodology.population_structure"],
        ),
    ]
    if any(
        d.absolute_difference is not None
        and d.absolute_difference >= NOTABLE_THRESHOLD
        for d in comparison.allele_frequency_deltas
    ):
        items.append(
            EvidenceItem(
                kind="research_direction",
                statement=(
                    f"Analyses of {label} that used global frequencies for "
                    "filtering, imputation reference panels, or risk-score "
                    "weighting are worth re-checking against Indian-specific "
                    "frequencies."
                ),
                derived_from=["comparison.allele_frequency_deltas"],
            )
        )
    return items
