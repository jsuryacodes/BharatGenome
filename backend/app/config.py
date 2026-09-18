"""Runtime configuration, read from the environment.

Every genomic / literature integration is off until its endpoint is set. That
is deliberate: an unset provider produces an honest "not configured" response
instead of a plausible-looking number.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

VERSION = "0.1.0"


def _env(name: str) -> str | None:
    value = os.environ.get(name, "").strip()
    return value or None


@dataclass(frozen=True)
class Settings:
    #: Base URL of an Indian-population frequency service (e.g. a GenomeIndia /
    #: IndiGen-backed API a teammate stands up). Never a bundled dataset.
    indian_provider_endpoint: str | None = None
    indian_provider_api_key: str | None = None

    #: Base URL of a global reference frequency service (e.g. a gnomAD proxy).
    global_provider_endpoint: str | None = None
    global_provider_api_key: str | None = None

    #: NCBI E-utilities base + optional key for the PubMed literature provider.
    pubmed_base_url: str | None = None
    pubmed_api_key: str | None = None

    allowed_origins: tuple[str, ...] = ("*",)

    @classmethod
    def from_env(cls) -> Settings:
        origins = _env("BHARATGENOME_ALLOWED_ORIGINS")
        return cls(
            indian_provider_endpoint=_env("INDIAN_PROVIDER_ENDPOINT"),
            indian_provider_api_key=_env("INDIAN_PROVIDER_API_KEY"),
            global_provider_endpoint=_env("GLOBAL_PROVIDER_ENDPOINT"),
            global_provider_api_key=_env("GLOBAL_PROVIDER_API_KEY"),
            pubmed_base_url=_env("PUBMED_BASE_URL"),
            pubmed_api_key=_env("PUBMED_API_KEY"),
            allowed_origins=(
                tuple(o.strip() for o in origins.split(",") if o.strip())
                if origins
                else ("*",)
            ),
        )


def get_settings() -> Settings:
    """Read fresh each call so tests can monkeypatch the environment."""
    return Settings.from_env()
