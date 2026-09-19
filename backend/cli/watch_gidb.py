"""Watch for GenomeIndia GI-DB coming back, and warm the cache the moment it does.

    python -m cli.watch_gidb              # poll every 60s until it recovers
    python -m cli.watch_gidb --once       # check once and exit
    python -m cli.watch_gidb --every 300  # poll every 5 minutes

GI-DB's database is offline: its PHP layer answers, but every MongoDB-backed
query throws a connection error. There is no client-side fix and no public bulk
download to fall back on, so the only thing to do is notice when it returns.

If it recovers before the demo, this re-runs the demo queries so GenomeIndia's
9,768 genomes are cached alongside IndiGen's 1,029 -- which will change some
labels, because a larger India-sampled cohort outweighs a smaller one.
"""

from __future__ import annotations

import argparse
import time

from app.core import breaker
from app.sources import genomeindia


def check() -> tuple[bool, str]:
    """One live probe. Bypasses the circuit breaker so a watch always tests."""
    breaker.reset("gidb")
    result = genomeindia.by_location("chr10:94942240-94942340")
    if result.status == "unavailable":
        return False, result.reason or "unavailable"
    n = result.data.get("count", 0)
    return True, f"{result.status}, {n} variant(s) in the probe window"


def warm_after_recovery() -> None:
    from cli.warm import main as warm_main
    print("\n  GI-DB is answering. Re-warming the demo queries so GenomeIndia")
    print("  data is cached alongside IndiGen ...\n")
    warm_main()
    print("\n  Re-run '.\\run.ps1 -Examples' to regenerate results\\ and the")
    print("  numbers quoted in the demo, which read from results\\index.json.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="watch_gidb")
    ap.add_argument("--once", action="store_true", help="check once and exit")
    ap.add_argument("--every", type=int, default=60, help="seconds between polls")
    args = ap.parse_args(argv)

    print("Watching GenomeIndia GI-DB (https://gidb.igib.res.in/api/query.php)")
    if not args.once:
        print(f"Polling every {args.every}s. Ctrl+C to stop.\n")

    while True:
        up, detail = check()
        stamp = time.strftime("%H:%M:%S")
        if up:
            print(f"  [{stamp}]  UP    {detail}")
            if not args.once:
                warm_after_recovery()
            return 0

        print(f"  [{stamp}]  down  {detail}")
        if args.once:
            print("\n  Still down. This is their database, not your code -- the "
                  "tool reports it\n  as 'unavailable', which is never treated "
                  "as evidence of absence.")
            return 1

        try:
            time.sleep(args.every)
        except KeyboardInterrupt:
            print("\n  stopped")
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
