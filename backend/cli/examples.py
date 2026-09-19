"""Regenerate the worked examples that ship with the write-up.

    python -m cli.examples

PS-H03 asks for "example outputs for a handful of real gene/variant queries".
Each query below was chosen because it exercises a different branch of the
assessment, so the example set doubles as an honest demonstration of where the
tool works and where it declines to answer.
"""

from __future__ import annotations

import json
from pathlib import Path

from app import service
from app.config import BASE_DIR

OUT_DIR = Path(BASE_DIR) / "results"

EXAMPLES = [
    ("rs1799853", "CYP2C9*2. Warfarin and NSAID metabolism. The headline case: "
                  "present in Indian data, but at a fraction of the European "
                  "frequency, and the diaspora proxy does not stand in for it."),
    ("rs1057910", "CYP2C9*3. The other major warfarin star allele, and the one "
                  "that is comparatively enriched in South Asians."),
    ("rs9923231", "VKORC1 -1639G>A. The single largest genetic contributor to "
                  "warfarin dose, and a textbook case of frequency divergence."),
    ("rs4244285", "CYP2C19*2. Clopidogrel non-response; high frequency across "
                  "South Asia."),
    ("CYP2C9", "Gene-level scan: which variants in this pharmacogene diverge "
               "most between India and European-ancestry reference data."),
    ("MTHFR", "A gene whose risk associations are widely quoted from European "
              "cohorts."),
]


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    index = []

    for query, why in EXAMPLES:
        print(f"\n=== {query} ===\n{why}")
        result = service.lookup(query)
        result["_why_this_example"] = why

        path = OUT_DIR / f"{query.replace(':', '_')}.json"
        path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")

        a = result["assessment"]
        fc = a["frequencies_compared"]
        row = {
            "query": query,
            "type": result["query_type"],
            "label": a["label"],
            "score": a["score"],
            "india_maf": fc.get("india_sampled_maf"),
            "european_maf": fc.get("european_ancestry_maf"),
            "proxy_maf": fc.get("diaspora_proxy_maf"),
            "fold_change": (round(2 ** a["india_log2_fold_change_vs_european"], 2)
                            if a.get("india_log2_fold_change_vs_european") is not None
                            else None),
            "proxy_error": a.get("diaspora_proxy_relative_error"),
            "sources_failed": result["coverage"]["sources_failed"],
            "papers": len((result.get("literature") or {}).get("papers", [])),
            "seconds": result["elapsed_seconds"],
            "file": path.name,
            "why": why,
        }
        index.append(row)
        print(f"  -> {a['label']}"
              + (f"  score {a['score']}" if a["score"] is not None else "")
              + f"  ({path.name})")

    (OUT_DIR / "index.json").write_text(
        json.dumps(index, indent=2, default=str), encoding="utf-8")

    print(f"\n{'=' * 78}\n  SUMMARY\n{'=' * 78}")
    print(f"  {'query':<12}{'label':<28}{'India':>9}{'Europe':>9}"
          f"{'fold':>8}{'proxy err':>11}")
    for r in index:
        def f(x, nd=4):
            return f"{x:.{nd}f}" if isinstance(x, (int, float)) else "       -"
        pe = (f"{r['proxy_error'] * 100:.0f}%" if r["proxy_error"] is not None else "-")
        fold = (f"{r['fold_change']:.2f}x" if r["fold_change"] is not None else "-")
        print(f"  {r['query']:<12}{r['label']:<28}{f(r['india_maf']):>9}"
              f"{f(r['european_maf']):>9}{fold:>8}{pe:>11}")
    print(f"\n  written to {OUT_DIR}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
