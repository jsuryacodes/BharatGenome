"""A generic HTTP adapter so a teammate can plug in a real service today.

Point `INDIAN_PROVIDER_ENDPOINT` / `GLOBAL_PROVIDER_ENDPOINT` at any service
that speaks this small contract and BharatGenome starts using real data with no
code change:

    GET  {endpoint}/identity?query=<q>&kind=<gene|variant|rsid>
         -> GenomicIdentity JSON (see app/schemas.py)

    GET  {endpoint}/frequencies?query=<q>&kind=<...>
         -> { "population_label": str, "dataset_version": str|null,
              "sample_size": int|null,
              "frequencies": [ {"allele": "A", "frequency": 0.61,
                                "allele_count": null, "allele_number": null} ] }

Unknown fields are ignored; missing fields fall back to the provider's own
metadata. Anything that fails is reported as `status="error"` with the reason —
never as a silently empty result.
"""

from __future__ import annotations

from typing import Any

import httpx

TIMEOUT = httpx.Timeout(10.0)


async def get_json(
    endpoint: str, path: str, params: dict[str, str], api_key: str | None
) -> dict[str, Any]:
    headers = {"authorization": f"Bearer {api_key}"} if api_key else {}
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        response = await client.get(
            f"{endpoint.rstrip('/')}/{path.lstrip('/')}",
            params=params,
            headers=headers,
        )
        response.raise_for_status()
        payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("provider returned a non-object JSON payload")
    return payload
