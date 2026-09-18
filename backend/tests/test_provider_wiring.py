"""With endpoints configured, the whole pipeline must produce a real comparison.

The stub below stands in for a teammate's future data service. It exists only
inside this test — no fabricated frequency is ever shipped in the application.
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

STUB_RESPONSES: dict[tuple[str, str], dict[str, Any]] = {
    ("https://indian.test", "identity"): {
        "resolved_query": "rs1801133",
        "kind": "rsid",
        "rsid": "rs1801133",
        "gene_symbol": "MTHFR",
        "chromosome": "1",
        "position": 11796321,
        "reference_allele": "G",
        "alternate_alleles": ["A"],
        "assembly": "GRCh38",
        "status": "ok",
    },
    ("https://indian.test", "frequencies"): {
        "population_label": "Indian population (stub)",
        "dataset_version": "stub-1",
        "sample_size": 8000,
        "frequencies": [
            {"allele": "G", "frequency": 0.6},
            {"allele": "A", "frequency": 0.4},
        ],
    },
    ("https://global.test", "frequencies"): {
        "population_label": "Global reference (stub)",
        "sample_size": 60000,
        "frequencies": [
            {"allele": "G", "frequency": 0.8},
            {"allele": "A", "frequency": 0.2},
        ],
    },
}


@pytest.fixture
def stub_providers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INDIAN_PROVIDER_ENDPOINT", "https://indian.test")
    monkeypatch.setenv("GLOBAL_PROVIDER_ENDPOINT", "https://global.test")
    monkeypatch.delenv("PUBMED_BASE_URL", raising=False)

    async def fake_get_json(
        endpoint: str, path: str, params: dict[str, str], api_key: str | None
    ) -> dict[str, Any]:
        return STUB_RESPONSES[(endpoint, path)]

    for module in ("app.providers.population",):
        monkeypatch.setattr(f"{module}.get_json", fake_get_json)


@pytest.mark.usefixtures("stub_providers")
def test_configured_providers_produce_a_full_comparison() -> None:
    body = client.post("/api/analyze", json={"query": "rs1801133"}).json()

    assert body["identity"]["gene_symbol"] == "MTHFR"
    assert body["identity"]["chromosome"] == "1"
    assert body["indian_population_data"][0]["status"] == "ok"
    assert body["global_population_data"][0]["status"] == "ok"

    comparison = body["comparison"]
    assert comparison["status"] == "ok"
    assert comparison["coverage"]["comparable"] is True
    assert comparison["evidence_assessment"]["confidence"] == "high"

    deltas = {d["allele"]: d for d in comparison["allele_frequency_deltas"]}
    assert deltas["A"]["indian_frequency"] == 0.4
    assert deltas["A"]["global_frequency"] == 0.2
    assert deltas["A"]["direction"] == "higher_in_indian"

    # Literature stays off, and the response says so rather than inventing papers.
    assert body["literature"]["status"] == "not_configured"
    assert body["literature"]["items"] == []

    configured = {
        s["provider_id"]: s["configured"] for s in body["provenance"]["sources"]
    }
    assert configured == {
        "indian-cohort": True,
        "global-aggregate": True,
        "pubmed": False,
    }
