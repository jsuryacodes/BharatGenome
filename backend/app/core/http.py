"""One HTTP entry point for every upstream source.

Three things this guarantees, because every source downstream relies on them:

  1. It never raises. A dead network returns None, which callers turn into an
     ``unavailable`` result -- never into ``absent``.
  2. It retries 5xx and honours 429 Retry-After, with per-host rate limiting.
  3. ``json_body`` refuses to hand back a non-JSON body. A PHP-backed upstream
     can answer HTTP 200 with ``Content-Type: application/json`` and a fatal
     error in the body; trusting the header there is exactly how a broken
     server gets misreported as "variant not found in India".
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Any
from urllib.parse import urlparse

import requests

from app.config import (
    HTTP_RETRIES,
    HTTP_TIMEOUT,
    HTTP_TOTAL_DEADLINE,
    RATE_LIMITS,
    USER_AGENT,
)

_BASE_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "application/json, text/plain, */*",
}

_calls: dict[str, deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def _throttle(url: str) -> None:
    host = urlparse(url).netloc
    limit = RATE_LIMITS.get(host)
    if not limit:
        return
    with _lock:
        q = _calls[host]
        now = time.time()
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            wait = 60 - (now - q[0]) + 0.1
            time.sleep(max(wait, 0))
            now = time.time()
            while q and now - q[0] > 60:
                q.popleft()
        q.append(time.time())


def request(method: str, url: str, *, tries: int | None = None,
            deadline: float | None = None,
            **kw: Any) -> requests.Response | None:
    """Returns a Response, or None. Never raises, and never outruns `deadline`.

    The per-attempt `timeout` bounds one attempt; `deadline` bounds the whole
    call. Both are needed. With retries and 429 backoff, a per-attempt timeout
    of 60s can keep a caller waiting several minutes on an upstream that has
    simply stopped answering -- which is what NCBI does once it decides a client
    has been impolite. Past the deadline the call gives up and returns None, and
    the caller turns that into `unavailable`, never into `absent`.
    """
    tries = tries or HTTP_RETRIES
    deadline = HTTP_TOTAL_DEADLINE if deadline is None else deadline
    started = time.monotonic()
    kw.setdefault("timeout", HTTP_TIMEOUT)
    kw["headers"] = {**_BASE_HEADERS, **kw.get("headers", {})}

    def remaining() -> float:
        return deadline - (time.monotonic() - started)

    def nap(seconds: float) -> bool:
        """Sleep, but never past the deadline. False means give up now."""
        left = remaining()
        if left <= 0:
            return False
        time.sleep(min(seconds, left))
        return remaining() > 0

    last = None
    for attempt in range(tries):
        left = remaining()
        if left <= 0:
            last = last or f"gave up after {deadline:.0f}s"
            break
        # Never let one attempt's timeout run past the deadline either.
        attempt_kw = {**kw,
                      "timeout": min(kw["timeout"], max(left, 1.0))}

        _throttle(url)
        try:
            r = requests.request(method, url, **attempt_kw)
        except Exception as exc:
            last = f"{type(exc).__name__}: {exc}"
            if not nap(1.5 * (attempt + 1)):
                break
            continue

        if r.status_code == 429:
            wait = float(r.headers.get("Retry-After", 10))
            last = "HTTP 429 rate limited"
            if not nap(min(wait, 62)):
                break
            continue
        if r.status_code >= 500:
            last = f"HTTP {r.status_code}"
            if not nap(2 * (attempt + 1)):
                break
            continue
        return r

    request.last_error = last  # type: ignore[attr-defined]
    return None


def json_body(r: requests.Response | None) -> Any | None:
    """Parsed JSON, or None if the body is not JSON *regardless of the header*."""
    if r is None:
        return None
    text = (r.text or "").lstrip()
    if not text or text[0] not in "{[\"":
        return None
    # A server-side crash serialised as a JSON string is not a JSON document.
    if text[0] == '"' and ("Fatal error" in text[:400] or "<br" in text[:80]):
        return None
    try:
        parsed = r.json()
    except Exception:
        return None
    if isinstance(parsed, str) and ("Fatal error" in parsed[:400]
                                   or parsed.lstrip().startswith("<")):
        return None
    return parsed


def looks_like_server_crash(r: requests.Response | None) -> str | None:
    """Return a short reason if the body is an upstream stack trace / HTML error."""
    if r is None:
        return None
    text = (r.text or "")[:600]
    if "Fatal error" in text or "Uncaught" in text:
        if "ConnectionTimeoutException" in text or "No suitable servers" in text:
            return "upstream database is down (MongoDB connection refused)"
        return "upstream server raised a fatal error"
    if text.lstrip().startswith("<!DOCTYPE") or text.lstrip().startswith("<html"):
        return "upstream returned an HTML page instead of JSON"
    return None
