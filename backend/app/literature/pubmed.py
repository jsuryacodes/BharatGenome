"""PubMed literature provider.

Unconfigured by default. Set `PUBMED_BASE_URL` (NCBI E-utilities, i.e.
https://eutils.ncbi.nlm.nih.gov/entrez/eutils) and optionally `PUBMED_API_KEY`
to turn it on.

Implementation note for the literature teammate: `search()` below is the only
method to fill in — esearch for PMIDs, then esummary for records, mapping each
into `LiteratureItem`. Everything upstream already consumes `LiteratureResult`.
"""

from __future__ import annotations

from typing import ClassVar

import httpx

from app.config import get_settings
from app.literature.base import LiteratureProvider
from app.providers.http_adapter import get_json
from app.schemas import LiteratureItem, LiteratureResult

PUBMED_ARTICLE_URL = "https://pubmed.ncbi.nlm.nih.gov/{pmid}/"


class PubMedProvider(LiteratureProvider):
    provider_id: ClassVar[str] = "pubmed"
    label: ClassVar[str] = "PubMed (NCBI E-utilities)"
    url: ClassVar[str | None] = "https://pubmed.ncbi.nlm.nih.gov/"

    def is_configured(self) -> bool:
        return get_settings().pubmed_base_url is not None

    def configuration_hint(self) -> str:
        return (
            "Set PUBMED_BASE_URL to the NCBI E-utilities base URL to enable "
            "literature search."
        )

    def _term(self, query: str, population_context: str | None) -> str:
        return f"{query} AND {population_context}" if population_context else query

    async def search(
        self, query: str, population_context: str | None, limit: int
    ) -> LiteratureResult:
        settings = get_settings()
        base = settings.pubmed_base_url
        if base is None:
            return LiteratureResult(
                provider_id=self.provider_id,
                status="not_configured",
                message=self.configuration_hint(),
                query=query,
            )

        params = {
            "db": "pubmed",
            "retmode": "json",
            "retmax": str(limit),
            "term": self._term(query, population_context),
        }
        if settings.pubmed_api_key:
            params["api_key"] = settings.pubmed_api_key

        try:
            search_payload = await get_json(base, "esearch.fcgi", params, None)
            pmids: list[str] = (
                search_payload.get("esearchresult", {}).get("idlist", []) or []
            )
            if not pmids:
                return LiteratureResult(
                    provider_id=self.provider_id,
                    status="no_data",
                    message="PubMed returned no records for this query.",
                    query=query,
                )
            summary_params = {"db": "pubmed", "retmode": "json", "id": ",".join(pmids)}
            if settings.pubmed_api_key:
                summary_params["api_key"] = settings.pubmed_api_key
            summary_payload = await get_json(base, "esummary.fcgi", summary_params, None)
        except (httpx.HTTPError, ValueError) as exc:
            return LiteratureResult(
                provider_id=self.provider_id,
                status="error",
                message=f"PubMed request failed: {exc}",
                query=query,
            )

        result = summary_payload.get("result", {})
        items = [
            _to_item(pmid, result[pmid], population_context)
            for pmid in pmids
            if isinstance(result.get(pmid), dict)
        ]
        return LiteratureResult(
            provider_id=self.provider_id,
            status="ok" if items else "no_data",
            query=query,
            items=items,
        )


def _to_item(
    pmid: str, record: dict[str, object], population_context: str | None
) -> LiteratureItem:
    pub_date = str(record.get("pubdate") or "")
    year = int(pub_date[:4]) if pub_date[:4].isdigit() else None
    raw_authors = record.get("authors")
    authors = [
        str(a["name"])
        for a in (raw_authors if isinstance(raw_authors, list) else [])
        if isinstance(a, dict) and a.get("name")
    ]
    return LiteratureItem(
        id=pmid,
        source="pubmed",
        title=str(record.get("title") or "Untitled record"),
        authors=authors,
        journal=str(record.get("fulljournalname") or "") or None,
        year=year,
        url=PUBMED_ARTICLE_URL.format(pmid=pmid),
        population_context=population_context,
    )


LITERATURE_PROVIDER: LiteratureProvider = PubMedProvider()
