"""A small circuit breaker, per source.

When a source is down it is usually down for the whole session. Without this,
every query re-pays the full retry-and-backoff cost for a service already known
to be failing -- with GI-DB offline that alone took a cold query from under ten
seconds to nearly two minutes, which is the difference between a demo and a
stall.

After ``FAILURE_THRESHOLD`` consecutive failures the breaker opens and calls
short-circuit for ``COOLDOWN_SECONDS``, then one trial call is allowed through.

The breaker changes *how fast* a source is reported as unavailable. It never
changes *what* is reported: a short-circuited call still returns ``unavailable``,
which is not evidence, exactly as a timed-out call would.
"""

from __future__ import annotations

import threading
import time
from typing import Any

FAILURE_THRESHOLD = 3
COOLDOWN_SECONDS = 120

_state: dict[str, dict[str, Any]] = {}
_lock = threading.Lock()


def _entry(name: str) -> dict[str, Any]:
    return _state.setdefault(name, {"failures": 0, "opened_at": 0.0, "last_reason": None})


def is_open(name: str) -> bool:
    """True when calls to this source should be skipped for now."""
    with _lock:
        e = _entry(name)
        if e["failures"] < FAILURE_THRESHOLD:
            return False
        if time.time() - e["opened_at"] >= COOLDOWN_SECONDS:
            # Let exactly one trial call through to test for recovery.
            e["failures"] = FAILURE_THRESHOLD - 1
            return False
        return True


def record_failure(name: str, reason: str | None = None) -> None:
    with _lock:
        e = _entry(name)
        e["failures"] += 1
        e["last_reason"] = reason
        if e["failures"] >= FAILURE_THRESHOLD:
            e["opened_at"] = time.time()


def record_success(name: str) -> None:
    with _lock:
        _state[name] = {"failures": 0, "opened_at": 0.0, "last_reason": None}


def last_reason(name: str) -> str | None:
    with _lock:
        return _entry(name).get("last_reason")


def cooldown_remaining(name: str) -> int:
    with _lock:
        e = _entry(name)
        if e["failures"] < FAILURE_THRESHOLD:
            return 0
        return max(0, int(COOLDOWN_SECONDS - (time.time() - e["opened_at"])))


def reset(name: str | None = None) -> None:
    with _lock:
        if name is None:
            _state.clear()
        else:
            _state.pop(name, None)
