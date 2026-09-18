"""Contract tests: the API must be honest when no provider is configured."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.providers.query import detect_query_kind

client = TestClient(app)


@pytest.fixture(autouse=True)
def _no_providers(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "INDIAN_PROVIDER_ENDPOINT",
        "GLOBAL_PROVIDER_ENDPOINT",
        "PUBMED_BASE_URL",
    ):
        monkeypatch.delenv(name, raising=False)


def test_health_lists_every_provider() -> None:
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    ids = {p["provider_id"] for p in body["providers"]}
    assert {"indian-cohort", "global-aggregate", "pubmed"} <= ids
    assert all(p["configured"] is False for p in body["providers"])


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("rs1801133", "rsid"),
        ("RS1801133", "rsid"),
        ("MTHFR", "gene"),
        ("chr1-11796321-G-A", "variant"),
        ("1:11796321:G:A", "variant"),
        ("NM_005957.5:c.665C>T", "variant"),
    ],
)
def test_query_kind_detection(query: str, expected: str) -> None:
    assert detect_query_kind(query) == expected


def test_explicit_kind_overrides_detection() -> None:
    assert detect_query_kind("rs1801133", "gene") == "gene"


def test_analyze_reports_missing_providers_instead_of_inventing_data() -> None:
    body = client.post("/api/analyze", json={"query": "MTHFR"}).json()

    assert body["identity"]["status"] == "not_configured"
    assert body["indian_population_data"][0]["status"] == "not_configured"
    assert body["global_population_data"][0]["status"] == "not_configured"

    comparison = body["comparison"]
    assert comparison["status"] == "no_data"
    assert comparison["coverage"]["comparable"] is False
    assert comparison["allele_frequency_deltas"] == []
    assert comparison["evidence_assessment"]["confidence"] == "unknown"

    assert body["literature"]["items"] == []
    codes = {limitation["code"] for limitation in body["limitations"]}
    assert {"research_prototype", "providers_not_configured"} <= codes
    assert all(source["configured"] is False for source in body["provenance"]["sources"])


def test_analyze_rejects_blank_query() -> None:
    assert client.post("/api/analyze", json={"query": "   "}).status_code == 422


def test_literature_search_reports_not_configured() -> None:
    body = client.post("/api/literature/search", json={"query": "MTHFR"}).json()
    assert body["status"] == "not_configured"
    assert body["items"] == []
