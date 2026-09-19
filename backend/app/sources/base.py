"""The contract every source obeys.

The four-state status is the scientific core of this prototype:

    ok           queried successfully, data found
    absent       queried successfully, genuinely not in this resource   <- EVIDENCE
    unavailable  the query could not be answered                        <- NOT evidence
    n/a          this resource has no endpoint for this query type      <- NOT a failure

Collapsing ``unavailable`` into ``absent`` is what turns a broken server into a
false scientific claim about Indian populations. Nothing downstream may treat
them as the same thing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

Status = Literal["ok", "absent", "unavailable", "n/a"]
Scope = Literal["india", "india_proxy", "global"]


@dataclass
class Frequency:
    """One allele-frequency observation, normalised across every source."""

    source: str
    population: str
    label: str
    allele: str | None
    af: float | None
    scope: Scope
    ac: int | None = None
    an: int | None = None
    sampled_in_india: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "population": self.population,
            "label": self.label,
            "allele": self.allele,
            "af": self.af,
            "ac": self.ac,
            "an": self.an,
            "scope": self.scope,
            "sampled_in_india": self.sampled_in_india,
        }


@dataclass
class SourceResult:
    source: str
    status: Status
    reason: str | None = None
    frequencies: list[Frequency] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)
    caveat: str | None = None

    @property
    def is_evidence(self) -> bool:
        """True only when this result may be used to argue presence or absence."""
        return self.status in ("ok", "absent")

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "status": self.status,
            "reason": self.reason,
            "caveat": self.caveat,
            "frequencies": [f.as_dict() for f in self.frequencies],
            **self.data,
        }


def ok(source: str, **kw: Any) -> SourceResult:
    return SourceResult(source=source, status="ok", **kw)


def absent(source: str, reason: str | None = None, **kw: Any) -> SourceResult:
    return SourceResult(source=source, status="absent", reason=reason, **kw)


def unavailable(source: str, reason: str, **kw: Any) -> SourceResult:
    return SourceResult(source=source, status="unavailable", reason=reason, **kw)


def not_applicable(source: str, reason: str, **kw: Any) -> SourceResult:
    return SourceResult(source=source, status="n/a", reason=reason, **kw)
