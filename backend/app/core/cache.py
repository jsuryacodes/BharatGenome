"""Disk cache. Lets the whole demo replay offline on venue wifi."""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any

from app.config import CACHE_DIR, CACHE_TTL_SECONDS, USE_CACHE


def _path(key: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", key)[:90]
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:10]
    return CACHE_DIR / f"{safe}__{digest}.json"


def get(key: str, ttl: int | None = None) -> Any | None:
    if not USE_CACHE:
        return None
    p = _path(key)
    if not p.exists():
        return None
    try:
        blob = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    age = time.time() - blob.get("_cached_at", 0)
    if age > (CACHE_TTL_SECONDS if ttl is None else ttl):
        return None
    return blob.get("value")


def put(key: str, value: Any) -> None:
    if not USE_CACHE:
        return
    try:
        _path(key).write_text(
            json.dumps({"_cached_at": time.time(), "value": value}, default=str),
            encoding="utf-8",
        )
    except Exception:
        pass  # a cache write must never break a query


def clear() -> int:
    n = 0
    for f in CACHE_DIR.glob("*.json"):
        try:
            f.unlink()
            n += 1
        except Exception:
            pass
    return n
