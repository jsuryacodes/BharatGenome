"""Pre-fetch every demo query into the cache.

Run this at home, on wifi that works. Afterwards the whole demo replays from
``cache/`` and a dead venue network cannot break it mid-sentence.

    python -m cli.warm
"""

from __future__ import annotations

import time

from app import service
from app.config import CACHE_DIR

QUERIES = [
    "rs1799853",   # CYP2C9*2  - the headline case
    "rs1057910",   # CYP2C9*3
    "rs9923231",   # VKORC1
    "rs4244285",   # CYP2C19*2
    "rs1801133",   # MTHFR C677T
    "CYP2C9",      # gene scan
    "MTHFR",
    "VKORC1",
]


def main() -> int:
    print(f"warming {len(QUERIES)} queries into {CACHE_DIR}\n")
    failures = []

    for q in QUERIES:
        started = time.time()
        try:
            result = service.lookup(q)
        except Exception as exc:
            print(f"  [FAIL] {q:<12} {type(exc).__name__}: {exc}")
            failures.append(q)
            continue

        label = result["assessment"]["label"]
        down = result["coverage"]["sources_failed"]
        papers = len((result.get("literature") or {}).get("papers", []))
        print(f"  [ok]   {q:<12} {label:<26} {papers} papers  "
              f"{time.time() - started:5.1f}s"
              + (f"   (down: {', '.join(down)})" if down else ""))

    n = len(list(CACHE_DIR.glob("*.json")))
    print(f"\n  {n} cached responses in {CACHE_DIR}")

    if failures:
        print(f"\n  {len(failures)} query/queries failed: {', '.join(failures)}")
        print("  Re-run when the network is better. A query that never warmed "
              "will simply be fetched live during the demo.")
    else:
        print("\n  All warm. The demo will now run without network access.")
        print("  Note: a source that was down while warming stays reported as "
              "'unavailable' - that is accurate, not a caching artefact.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
