"""The comparison engine is the only place numbers are derived — pin it down."""

from __future__ import annotations

import pytest

from app.comparison.engine import build_evidence, run_comparison
from app.schemas import AlleleFrequency, GenomicIdentity, PopulationEvidence


def _evidence(
    scope: str, freqs: dict[str, float | None], *, sample_size: int | None = 10_000
) -> PopulationEvidence:
    return PopulationEvidence(
        provider_id=f"{scope}-test",
        provider_label=f"{scope} test provider",
        population_label=f"{scope} population",
        population_scope=scope,  # type: ignore[arg-type]
        sample_size=sample_size,
        frequencies=[AlleleFrequency(allele=a, frequency=f) for a, f in freqs.items()],
        status="ok",
    )


IDENTITY = GenomicIdentity(resolved_query="rs1", kind="rsid", rsid="rs1", status="ok")


def test_divergent_frequencies_are_flagged_with_direction_and_fold_change() -> None:
    result = run_comparison(
        [_evidence("indian", {"A": 0.6, "G": 0.4})],
        [_evidence("global", {"A": 0.8, "G": 0.2})],
    )

    assert result.status == "ok"
    assert result.coverage.comparable is True
    deltas = {d.allele: d for d in result.allele_frequency_deltas}
    assert deltas["G"].direction == "higher_in_indian"
    assert deltas["G"].absolute_difference == pytest.approx(0.2)
    assert deltas["G"].fold_change == pytest.approx(2.0)
    assert deltas["A"].direction == "higher_in_global"
    assert "more common in the Indian population" in result.summary


def test_close_frequencies_are_called_similar() -> None:
    result = run_comparison(
        [_evidence("indian", {"A": 0.51, "G": 0.49})],
        [_evidence("global", {"A": 0.50, "G": 0.50})],
    )
    assert {d.direction for d in result.allele_frequency_deltas} == {"similar"}
    assert "closely" in result.summary


def test_missing_side_blocks_comparison_and_confidence() -> None:
    missing = PopulationEvidence(
        provider_id="indian-test",
        provider_label="indian test provider",
        population_label="Indian population",
        population_scope="indian",
        status="not_configured",
        message="Set INDIAN_PROVIDER_ENDPOINT.",
    )
    result = run_comparison([missing], [_evidence("global", {"A": 0.8, "G": 0.2})])

    assert result.status == "no_data"
    assert result.allele_frequency_deltas == []
    assert result.evidence_assessment.confidence == "unknown"
    assert any("Set INDIAN_PROVIDER_ENDPOINT." in n for n in result.coverage.notes)

    evidence = build_evidence(IDENTITY, result)
    assert [e.kind for e in evidence] == ["caveat"]


def test_allele_present_in_only_one_population_has_unknown_direction() -> None:
    result = run_comparison(
        [_evidence("indian", {"A": 0.7, "T": 0.3})],
        [_evidence("global", {"A": 1.0})],
    )
    deltas = {d.allele: d for d in result.allele_frequency_deltas}
    assert deltas["T"].direction == "unknown"
    assert deltas["T"].global_frequency is None
    assert deltas["T"].absolute_difference is None


def test_small_cohorts_lower_the_confidence() -> None:
    result = run_comparison(
        [_evidence("indian", {"A": 0.6, "G": 0.4}, sample_size=120)],
        [_evidence("global", {"A": 0.8, "G": 0.2})],
    )
    assert result.evidence_assessment.confidence == "low"


def test_divergence_yields_a_research_direction() -> None:
    result = run_comparison(
        [_evidence("indian", {"A": 0.6, "G": 0.4})],
        [_evidence("global", {"A": 0.8, "G": 0.2})],
    )
    kinds = {e.kind for e in build_evidence(IDENTITY, result)}
    assert kinds == {"observation", "caveat", "research_direction"}
