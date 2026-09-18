"""Provider dispatch and degradation.

Nothing here spends a real request. What is being pinned is that every way an
LLM call can fail produces a stated reason rather than an exception or, worse,
silence that a caller reads as an empty answer.
"""

from __future__ import annotations

import json

from app.llm import client
from app.llm.providers import PROVIDERS, GeminiProvider, TxGemmaProvider


def test_disabled_reports_why(monkeypatch):
    monkeypatch.setattr(client, "LLM_ENABLED", False)
    result = client.complete("write something")
    assert result.status == "disabled"
    assert "TS_LLM_ENABLED" in result.reason


def test_unknown_provider_names_the_valid_ones(monkeypatch):
    monkeypatch.setattr(client, "LLM_ENABLED", True)
    monkeypatch.setattr(client, "LLM_PROVIDER", "gpt-9")
    result = client.complete("write something")
    assert result.status == "not_configured"
    for name in ("anthropic", "gemini", "txgemma"):
        assert name in result.reason


def test_dispatch_reaches_the_selected_provider(monkeypatch):
    calls = []

    class Stub:
        name = "stub"

        def availability(self):
            return {"available": True, "model": "stub-1"}

        def complete(self, prompt, *, max_tokens=None):
            calls.append(prompt)
            from app.llm.providers import LLMResult
            return LLMResult(status="ok", text="done", provider="stub")

    monkeypatch.setattr(client, "LLM_ENABLED", True)
    monkeypatch.setattr(client, "LLM_PROVIDER", "stub")
    monkeypatch.setitem(PROVIDERS, "stub", Stub())

    result = client.complete("instruction", payload={"maf": 0.031})
    assert result.ok and result.text == "done"
    # The payload must reach the model, serialised, or every rule in the system
    # prompt about "use only the payload" is unenforceable.
    assert "<payload>" in calls[0] and "0.031" in calls[0]


def test_payload_serialisation_is_stable():
    """An unstable key order silently defeats prompt caching."""
    from app.llm.providers import build_prompt
    a = build_prompt("x", {"b": 1, "a": 2})
    b = build_prompt("x", {"a": 2, "b": 1})
    assert a == b


# --- TxGemma ------------------------------------------------------------------

def test_txgemma_without_a_token_explains_the_gate(monkeypatch):
    provider = TxGemmaProvider()
    monkeypatch.setattr("app.llm.providers.TXGEMMA_API_KEY", "")
    monkeypatch.setattr("app.llm.providers.TXGEMMA_BASE_URL",
                        "https://router.huggingface.co/v1")
    state = provider.availability()
    assert state["available"] is False
    assert "HF_TOKEN" in state["reason"]
    assert "gated" in state["reason"]


def test_txgemma_allows_a_local_endpoint_without_a_token(monkeypatch):
    provider = TxGemmaProvider()
    monkeypatch.setattr("app.llm.providers.TXGEMMA_API_KEY", "")
    monkeypatch.setattr("app.llm.providers.TXGEMMA_BASE_URL",
                        "http://localhost:8000/v1")
    monkeypatch.setattr("app.llm.providers.TXGEMMA_MODEL",
                        "google/txgemma-9b-chat")
    assert provider.availability()["available"] is True


def test_txgemma_rejects_a_predict_checkpoint(monkeypatch):
    """The -predict weights answer Therapeutics Data Commons prompts. Pointed at
    a report they return a benchmark label, not prose, so the misconfiguration
    is caught before a request is spent."""
    provider = TxGemmaProvider()
    monkeypatch.setattr("app.llm.providers.TXGEMMA_API_KEY", "hf_x")
    monkeypatch.setattr("app.llm.providers.TXGEMMA_MODEL",
                        "google/txgemma-9b-predict")
    state = provider.availability()
    assert state["available"] is False
    assert "-chat" in state["reason"]


def test_txgemma_folds_the_system_prompt_into_the_user_turn(monkeypatch):
    """Gemma's chat template has no system role and most servers reject one.
    Dropping it would discard the entire 'invent no numbers' contract."""
    sent = {}

    class Response:
        status_code = 200
        text = '{"choices": [{"message": {"content": "narrative"}}]}'

        def json(self):
            return {"choices": [{"message": {"content": "narrative"}}],
                    "model": "google/txgemma-9b-chat", "usage": {}}

    def fake_request(method, url, **kw):
        sent.update(kw.get("json") or {})
        return Response()

    monkeypatch.setattr("app.llm.providers.request", fake_request)
    monkeypatch.setattr("app.llm.providers.TXGEMMA_API_KEY", "hf_x")

    result = TxGemmaProvider().complete("instruction")
    assert result.ok and result.text == "narrative"
    assert [m["role"] for m in sent["messages"]] == ["user"]
    assert "Never state a genomic figure" in sent["messages"][0]["content"]
    assert "instruction" in sent["messages"][0]["content"]


def test_txgemma_unreachable_endpoint_is_an_error_not_an_empty_answer(monkeypatch):
    monkeypatch.setattr("app.llm.providers.request", lambda *a, **kw: None)
    monkeypatch.setattr("app.llm.providers.TXGEMMA_API_KEY", "hf_x")
    result = TxGemmaProvider().complete("instruction")
    assert result.status == "error"
    assert "unreachable" in result.reason


def test_txgemma_http_error_carries_the_detail(monkeypatch):
    class Response:
        status_code = 403
        text = "model is gated"

    monkeypatch.setattr("app.llm.providers.request", lambda *a, **kw: Response())
    monkeypatch.setattr("app.llm.providers.TXGEMMA_API_KEY", "hf_x")
    result = TxGemmaProvider().complete("instruction")
    assert result.status == "error"
    assert "403" in result.reason and "gated" in result.reason


# --- Gemini -------------------------------------------------------------------

class _GeminiResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code
        self.text = json.dumps(payload)

    def json(self):
        return self._payload


def _gemini(monkeypatch, payload, status_code=200):
    sent = {}

    def fake_request(method, url, **kw):
        sent["url"] = url
        sent["json"] = kw.get("json") or {}
        sent["headers"] = kw.get("headers") or {}
        return _GeminiResponse(payload, status_code)

    monkeypatch.setattr("app.llm.providers.request", fake_request)
    monkeypatch.setattr("app.llm.providers.GEMINI_API_KEY", "k")
    return sent, GeminiProvider().complete("instruction")


def test_gemini_without_a_key_points_at_ai_studio(monkeypatch):
    monkeypatch.setattr("app.llm.providers.GEMINI_API_KEY", "")
    state = GeminiProvider().availability()
    assert state["available"] is False
    assert "GEMINI_API_KEY" in state["reason"]


def test_gemini_uses_a_real_system_instruction(monkeypatch):
    """Gemini, unlike Gemma, has a systemInstruction field. The rules belong
    there; putting them in the user turn or dropping them would discard the
    whole 'introduce no numbers of your own' contract."""
    sent, result = _gemini(monkeypatch, {
        "candidates": [{"content": {"parts": [{"text": "narrative"}]},
                        "finishReason": "STOP"}],
        "modelVersion": "gemini-3.8-flash",
    })
    assert result.ok and result.text == "narrative"
    system = sent["json"]["systemInstruction"]["parts"][0]["text"]
    assert "Never state a genomic figure" in system
    assert sent["json"]["contents"][0]["parts"][0]["text"] == "instruction"
    assert sent["headers"]["x-goog-api-key"] == "k"


def test_gemini_thought_parts_never_reach_the_report(monkeypatch):
    """The 3.x models return their reasoning as parts flagged `thought` in the
    same block as the answer. Concatenating blindly pastes the model thinking
    aloud into the middle of a research report."""
    _, result = _gemini(monkeypatch, {
        "candidates": [{"content": {"parts": [
            {"text": "Let me work through the frequencies...", "thought": True},
            {"text": "The Indian MAF is lower."},
        ]}, "finishReason": "STOP"}],
    })
    assert result.text == "The Indian MAF is lower."
    assert "work through" not in result.text


def test_gemini_reports_usage_including_thinking(monkeypatch):
    _, result = _gemini(monkeypatch, {
        "candidates": [{"content": {"parts": [{"text": "x"}]},
                        "finishReason": "STOP"}],
        "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 2,
                          "thoughtsTokenCount": 40},
    })
    assert result.usage == {"input_tokens": 10, "output_tokens": 2,
                            "thinking_tokens": 40}


def test_gemini_quota_error_names_the_working_tier(monkeypatch):
    _, result = _gemini(monkeypatch, {"error": {"code": 429}}, status_code=429)
    assert result.status == "error"
    assert "quota" in result.reason and "flash" in result.reason


def test_gemini_blocked_prompt_is_a_refusal_with_a_reason(monkeypatch):
    """A prompt blocked before generation reports why in promptFeedback and
    nowhere else; without reading it the caller sees an unexplained blank."""
    _, result = _gemini(monkeypatch, {"promptFeedback": {"blockReason": "SAFETY"}})
    assert result.status == "refused"
    assert "SAFETY" in result.reason


def test_gemini_safety_stop_is_a_refusal(monkeypatch):
    _, result = _gemini(monkeypatch, {
        "candidates": [{"content": {"parts": []}, "finishReason": "SAFETY"}]})
    assert result.status == "refused"


def test_gemini_empty_text_explains_the_token_budget(monkeypatch):
    """A thinking model that spends its whole budget reasoning returns no text
    at all. 'Empty response' is useless; the cause is actionable."""
    _, result = _gemini(monkeypatch, {
        "candidates": [{"content": {"parts": [
            {"text": "thinking...", "thought": True}]},
            "finishReason": "MAX_TOKENS"}]})
    assert result.status == "error"
    assert "MAX_TOKENS" in result.reason
    assert "TS_LLM_MAX_TOKENS" in result.reason


def test_gemini_unreachable_is_an_error_not_an_empty_answer(monkeypatch):
    monkeypatch.setattr("app.llm.providers.request", lambda *a, **kw: None)
    monkeypatch.setattr("app.llm.providers.GEMINI_API_KEY", "k")
    result = GeminiProvider().complete("instruction")
    assert result.status == "error"
    assert "unreachable" in result.reason
