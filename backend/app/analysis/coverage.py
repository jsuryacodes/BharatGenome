"""Four-state coverage roll-up.

The only job of this module is to answer, honestly: *which resources actually
answered, and what did they say?* It never converts silence into a finding.
"""

from __future__ import annotations

from typing import Any

from app.sources.base import SourceResult

#: India-sampled resources that can answer an allele-frequency question. The
#: CSIR Alu callset is India-sampled too, but it holds structural variants only
#: and is deliberately left out: "absent from a mobile-element callset" must
#: never be allowed to stand in for "absent from Indian data".
INDIA_SOURCES = ("indigen", "indigen_vcf")
GLOBAL_SOURCES = ("1000genomes", "gnomad")


def summarise(sources: dict[str, SourceResult]) -> dict[str, Any]:
    def status(name: str) -> str:
        r = sources.get(name)
        return r.status if r else "unavailable"

    india = {k: status(k) for k in INDIA_SOURCES if k in sources}
    glob = {k: status(k) for k in GLOBAL_SOURCES if k in sources}
    allsrc = {**india, **glob}

    india_ok = [k for k, v in india.items() if v == "ok"]
    india_absent = [k for k, v in india.items() if v == "absent"]
    india_failed = [k for k, v in india.items() if v == "unavailable"]
    global_ok = [k for k, v in glob.items() if v == "ok"]
    global_absent = [k for k, v in glob.items() if v == "absent"]
    failed = [k for k, v in allsrc.items() if v == "unavailable"]
    skipped = [k for k, v in allsrc.items() if v == "n/a"]

    # india_queried is the gate on every downstream claim about India.
    india_queried = bool(india_ok or india_absent)

    if not india_queried:
        verdict = (
            "INSUFFICIENT DATA - no India-sampled resource could be queried. "
            "This is a tooling gap, not a finding about this query."
        )
    elif india_ok and global_ok:
        verdict = (
            "COMPARABLE - present in both global and India-sampled resources. "
            "A frequency comparison is meaningful."
        )
    elif india_ok and not global_ok and global_absent:
        verdict = (
            "INDIA-ENRICHED - found in India-sampled resources but absent from "
            "the global panels queried. Likely invisible to Eurocentric tools."
        )
    elif india_ok:
        verdict = (
            "PRESENT IN INDIAN DATA - global comparison incomplete; "
            "interpret the frequency table with that in mind."
        )
    elif india_absent and global_ok:
        verdict = (
            "POSSIBLE GAP - present globally, genuinely absent from the "
            "India-sampled resources that answered. Check cohort size before "
            "concluding; absence from a 1,029-genome panel is weak evidence."
        )
    else:
        verdict = "NOT FOUND - absent from every resource that answered."

    return {
        "verdict": verdict,
        "india_queried": india_queried,
        "india_sources_ok": india_ok,
        "india_sources_absent": india_absent,
        "india_sources_failed": india_failed,
        "global_sources_ok": global_ok,
        "global_sources_absent": global_absent,
        "sources_failed": failed,
        "sources_not_applicable": skipped,
        "status_detail": allsrc,
        "failure_notice": (
            "Sources listed in sources_failed were NOT queried successfully. "
            "Treat them as unknown, never as absence."
            if failed else None
        ),
    }
