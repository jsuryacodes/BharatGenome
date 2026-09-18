"""Classify a raw search string into a gene / variant / rsID."""

from __future__ import annotations

import re

from app.schemas import QueryKind, ResolvedQueryKind

_RSID = re.compile(r"^rs\d+$", re.IGNORECASE)
# chr1-155235252-A-G, 1:155235252:A:G, NC_000001.11:g.155235252A>G
_VARIANT = re.compile(
    r"^(chr)?[\dxXyYmM]{1,2}[:\-_]\d+[:\-_][ACGTN]+[:\-_>][ACGTN]+$"
    r"|^\w+\.\d+:[cgnmpr]\..+$"
    r"|^[cgnmpr]\..+$",
    re.IGNORECASE,
)
_GENE = re.compile(r"^[A-Za-z][A-Za-z0-9\-]{0,19}$")


def detect_query_kind(query: str, requested: QueryKind = "auto") -> ResolvedQueryKind:
    """Resolve `auto` to a concrete kind; otherwise honour what was asked for."""
    if requested != "auto":
        return requested

    candidate = query.strip()
    if _RSID.match(candidate):
        return "rsid"
    if _VARIANT.match(candidate):
        return "variant"
    if _GENE.match(candidate):
        return "gene"
    # Anything else is most usefully treated as a variant notation we could not
    # parse; the provider reports why rather than us guessing a gene symbol.
    return "variant"
