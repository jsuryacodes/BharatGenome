"""Provider dispatch.

What the model is allowed to do
-------------------------------
Write prose about numbers it was given. That is the whole remit. Every
frequency, fold change, coverage state and citation in a report is produced by
the deterministic pipeline and passed *in*; the model's job is to explain what
they mean to a researcher, not to recall genomics from training.

This matters more here than in most applications. A model asked "what is the
frequency of rs1799853 in Indians?" will answer from memory, fluently, and be
wrong -- and a wrong allele frequency attributed to GenomeIndia is exactly the
sort of claim this service exists to prevent. So the rules are in the system
prompt, the payload carries everything needed to follow them, and every summary
is labelled with the model that wrote it.

Degradation
-----------
An unset key, a missing package, a network failure and a refusal all land in the
same place: ``status != "ok"`` with a ``reason``. The report is then assembled
without a narrative and says so. Nothing else in the pipeline depends on this
module, by design -- the numbers stand on their own.
"""

from __future__ import annotations

from typing import Any

from app.config import LLM_ENABLED, LLM_PROVIDER
from app.llm.providers import PROVIDERS, LLMProvider, LLMResult, build_prompt


def _provider() -> LLMProvider | None:
    return PROVIDERS.get(LLM_PROVIDER)


def availability() -> dict[str, Any]:
    """Why the LLM will or will not run, without running it."""
    if not LLM_ENABLED:
        return {"available": False, "provider": LLM_PROVIDER,
                "reason": "disabled by TS_LLM_ENABLED=0"}
    provider = _provider()
    if provider is None:
        return {"available": False, "provider": LLM_PROVIDER,
                "reason": f"unknown TS_LLM_PROVIDER '{LLM_PROVIDER}'; "
                          f"expected one of: {', '.join(sorted(PROVIDERS))}"}
    return {"provider": provider.name, **provider.availability()}


def complete(instruction: str, *, payload: dict[str, Any] | None = None,
             max_tokens: int | None = None) -> LLMResult:
    """One request. Returns a result object; never raises."""
    ready = availability()
    if not ready.get("available"):
        status = "disabled" if not LLM_ENABLED else "not_configured"
        return LLMResult(status=status, provider=LLM_PROVIDER,
                         reason=ready.get("reason"))
    provider = _provider()
    assert provider is not None  # availability() already rejected an unknown one
    return provider.complete(build_prompt(instruction, payload),
                             max_tokens=max_tokens)
