"""The HTTP layer's two independent bounds.

`timeout` bounds one attempt; `deadline` bounds the whole call. Without the
second, three retries against an upstream that has stopped answering -- which is
what NCBI does once it decides a client has been impolite -- block a caller for
minutes while every attempt burns the full per-attempt timeout.
"""

from __future__ import annotations

import pytest

from app.core import http


class _Response:
    def __init__(self, status_code=200, headers=None, text="{}"):
        self.status_code = status_code
        self.headers = headers or {}
        self.text = text


def test_deadline_caps_a_call_that_keeps_timing_out(monkeypatch):
    attempts = []
    clock = {"now": 0.0}

    monkeypatch.setattr(http.time, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(http.time, "sleep",
                        lambda seconds: clock.__setitem__("now",
                                                          clock["now"] + seconds))

    def always_times_out(method, url, **kw):
        attempts.append(kw["timeout"])
        clock["now"] += kw["timeout"]          # the attempt burns its timeout
        raise TimeoutError("no answer")

    monkeypatch.setattr(http.requests, "request", always_times_out)

    assert http.request("GET", "https://example.test/x", tries=5,
                        deadline=30, timeout=20) is None
    # Without the deadline this would be 5 x 20s of attempts plus backoff. The
    # second attempt is shortened so it cannot run past the deadline either.
    assert clock["now"] <= 30
    assert attempts[0] == 20
    assert attempts[1] < 20


def test_deadline_stops_retrying_a_rate_limited_host(monkeypatch):
    calls = {"n": 0}
    clock = {"now": 0.0}
    monkeypatch.setattr(http.time, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(http.time, "sleep",
                        lambda s: clock.__setitem__("now", clock["now"] + s))

    def rate_limited(method, url, **kw):
        calls["n"] += 1
        return _Response(429, {"Retry-After": "60"})

    monkeypatch.setattr(http.requests, "request", rate_limited)

    assert http.request("GET", "https://example.test/x", tries=3,
                        deadline=10) is None
    # One 60s Retry-After already exceeds a 10s deadline, so there is no point
    # making a second request.
    assert calls["n"] == 1
    assert clock["now"] <= 10


def test_a_successful_response_is_returned_immediately(monkeypatch):
    monkeypatch.setattr(http.requests, "request",
                        lambda method, url, **kw: _Response(200))
    assert http.request("GET", "https://example.test/x").status_code == 200


def test_server_errors_are_retried_within_the_deadline(monkeypatch):
    statuses = [500, 503, 200]
    seen = []
    monkeypatch.setattr(http.time, "sleep", lambda s: None)

    def flaky(method, url, **kw):
        status = statuses[len(seen)]
        seen.append(status)
        return _Response(status)

    monkeypatch.setattr(http.requests, "request", flaky)
    assert http.request("GET", "https://example.test/x", tries=3).status_code == 200
    assert seen == [500, 503, 200]


def test_failure_reason_is_recorded(monkeypatch):
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    monkeypatch.setattr(http.requests, "request",
                        lambda method, url, **kw: _Response(503))
    assert http.request("GET", "https://example.test/x", tries=2) is None
    assert "503" in http.request.last_error


@pytest.mark.parametrize("body", [
    '"<br /> <b>Fatal error</b>: Uncaught MongoDB\\\\Driver..."',
    "<!DOCTYPE html><html>nope</html>",
    "",
])
def test_json_body_refuses_a_non_json_payload(body):
    """A PHP-backed source can answer HTTP 200 with `Content-Type:
    application/json` and a fatal error in the body. Trusting the header there
    is how a broken server becomes a false claim that a variant is absent from
    India."""
    assert http.json_body(_Response(200, text=body)) is None
