"""Command-line front end - the fastest way to demo without a browser.

    python -m cli.query rs1799853
    python -m cli.query CYP2C9 --no-literature
    python -m cli.query rs1799853 --json > result.json
    python -m cli.query --health
"""

from __future__ import annotations

import argparse
import json
import sys

from app import service
from app.config import SAFETY_NOTE

BAR = "=" * 74
SUB = "-" * 74


def _fmt(x, nd=4):
    return f"{x:.{nd}f}" if isinstance(x, (int, float)) else "-"


def print_health() -> None:
    print(BAR)
    print("  SOURCE HEALTH CHECK")
    print(BAR)
    h = service.health()
    for c in h["checks"]:
        print(f"  [{'UP  ' if c['up'] else 'DOWN'}]  {c['source']}")
    if h.get("note"):
        print(f"\n  {h['note']}")
    if h.get("warning"):
        print(f"\n  !! {h['warning']}")
    print()


def print_result(res: dict) -> None:
    print()
    print(BAR)
    print(f"  {res['query_type'].upper()}: {res['query']}"
          + (f"   (gene {res['gene_symbol']})" if res.get("gene_symbol") else ""))
    print(f"  {res['assembly']}")
    print(BAR)

    print(f"\n{SUB}\n  SOURCES\n{SUB}")
    for name, s in res["sources"].items():
        mark = {"ok": "+", "absent": "0", "unavailable": "!", "n/a": "."}[s["status"]]
        line = f"  [{mark}] {name:<14} {s['status']:<12} {s['source']}"
        print(line)
        if s.get("reason"):
            print(f"        {s['reason']}")

    print(f"\n{SUB}\n  COVERAGE\n{SUB}")
    print(f"  {res['coverage']['verdict']}")
    if res["coverage"].get("failure_notice"):
        print(f"  ! {res['coverage']['failure_notice']}")

    a = res["assessment"]
    print(f"\n{SUB}\n  REPRESENTATION / TRANSFERABILITY\n{SUB}")
    score_text = a["score"] if a["score"] is not None else "n/a"
    print(f"  {a['label']}  (score {score_text}/100)")
    print(f"  {a['label_text']}")
    fc = a["frequencies_compared"]
    print()
    print(f"  {'India-sampled MAF':<28} {_fmt(fc['india_sampled_maf'])}"
          + (f"   (AN {fc['india_allele_number']:,})"
             if fc.get("india_allele_number") else ""))
    print(f"  {'European-ancestry MAF':<28} {_fmt(fc['european_ancestry_maf'])}")
    print(f"  {'Diaspora S-Asian proxy MAF':<28} {_fmt(fc['diaspora_proxy_maf'])}")
    print(f"  {'Global panel MAF':<28} {_fmt(fc['global_maf'])}")
    if a.get("india_log2_fold_change_vs_european") is not None:
        print(f"  {'India/Europe fold change':<28} "
              f"{2 ** a['india_log2_fold_change_vs_european']:.2f}x")
    if a.get("diaspora_proxy_relative_error") is not None:
        print(f"  {'Proxy error vs real India':<28} "
              f"{a['diaspora_proxy_relative_error'] * 100:.0f}%")
    if a.get("cohort_basis"):
        print()
        print(f"  {a['cohort_basis']}")
    print()
    for e in a["evidence"]:
        print(f"  - {e}")
    if a.get("gene_scan_note"):
        print(f"\n  {a['gene_scan_note']}")

    gs = res.get("gene_scan")
    if gs and gs.get("top_divergent"):
        print(f"\n{SUB}\n  MOST DIVERGENT VARIANTS IN {gs.get('gene')}"
              f"  ({gs['n_india_enriched']} India-enriched)\n{SUB}")
        header = (f"  {'variant':<16}{'rsID':<14}{'India':>8}{'Europe':>9}"
                  f"{'fold':>8}  consequence")
        print(header)
        for v in gs["top_divergent"][:12]:
            pos = f"{v['chrom']}:{v['pos']}"
            fold = (f"{v['fold_change_vs_european']:.1f}x"
                    if v.get("fold_change_vs_european") else "  --")
            eur = (f"{v['maf_european_annotated']:.4f}"
                   if v.get("maf_european_annotated") is not None else "       -")
            flag = " *" if v["india_enriched"] else "  "
            print(f"  {pos:<16}{(v['rsid'] or '-'):<14}"
                  f"{v['maf_india']:>8.4f}{eur:>9}{fold:>8}{flag}"
                  f"{(v.get('consequence') or v.get('region') or '')[:24]}")
        print("\n  *  = common in India, near-absent in European-ancestry data")
        print("  -- = never observed in European-ancestry data, so no fold "
              "change is defined")
        if gs.get("protein_altering_divergent"):
            print(f"\n  Protein-altering and divergent "
                  f"({len(gs['protein_altering_divergent'])}):")
            for v in gs["protein_altering_divergent"][:6]:
                print(f"    {v['chrom']}:{v['pos']} {v['rsid'] or '-'}  "
                      f"{v.get('consequence')}  India {v['maf_india']:.4f}  "
                      f"{(v.get('aa_change') or '')[:46]}")
        print(f"\n  {gs['caveat']}")

    lit = res.get("literature")
    if lit and lit.get("papers"):
        print(f"\n{SUB}\n  LITERATURE  ({len(lit['papers'])} papers, "
              f"{lit.get('n_india_relevant', 0)} India-relevant, "
              f"{lit.get('n_open_access', 0)} open access)\n{SUB}")
        for p in lit["papers"]:
            tags = "".join([
                "[IN]" if p["india_relevant"] else "    ",
                "[TR]" if p["transferability_relevant"] else "    ",
                "[OA]" if p["open_access"] else "    ",
            ])
            print(f"  {tags} {p['title'][:78]}")
            print(f"       {p.get('journal')}, {p.get('year')} - {p['url']}")
    elif lit:
        print(f"\n{SUB}\n  LITERATURE\n{SUB}\n  no papers found")

    print(f"\n  completed in {res['elapsed_seconds']}s")
    print(f"\n  {SAFETY_NOTE}\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="teachsurge",
        description="Population-aware representation & transferability lookup (PS-H03).",
    )
    ap.add_argument("query", nargs="?", help="rsID, gene symbol, or chrN:start-end")
    ap.add_argument("--no-literature", action="store_true")
    ap.add_argument("--max-papers", type=int, default=8)
    ap.add_argument("--json", action="store_true", help="emit raw JSON only")
    ap.add_argument("--save", metavar="PATH", help="also write the full JSON here")
    ap.add_argument("--health", action="store_true", help="check sources and exit")
    args = ap.parse_args(argv)

    if args.health:
        print_health()
        return 0
    if not args.query:
        ap.error("a query is required (or use --health)")

    res = service.lookup(args.query, literature=not args.no_literature,
                         max_papers=args.max_papers)

    if args.json:
        print(json.dumps(res, indent=2, default=str))
    else:
        print_result(res)

    if args.save:
        with open(args.save, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=2, default=str)
        if not args.json:
            print(f"  saved -> {args.save}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
