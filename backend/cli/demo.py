"""The scripted jury demo.

    python -m cli.demo

Five beats, in order, each pausing so you can talk over it:

  1. The problem, stated as a fact about the reference panels themselves.
  2. The headline query, end to end.
  3. The measurement that is specific to this work: how wrong the standard
     diaspora proxy is, and how you would never have known.
  4. The honesty check - a down source must not become a finding.
  5. The gene-level scan a researcher would actually use.

Press Enter between beats. ``--auto`` runs straight through without pausing.
"""

from __future__ import annotations

import argparse
import json
import sys

from app import service
from app.analysis import coverage as coverage_mod
from app.analysis import transferability
from app.config import BASE_DIR, COHORTS, SAFETY_NOTE
from app.sources.base import Frequency, ok, unavailable
from cli.query import print_result

BAR = "=" * 74

_AUTO = False


def beat(title: str) -> None:
    print(f"\n\n{BAR}\n  {title}\n{BAR}")
    if not _AUTO:
        try:
            input("\n  [Enter] ")
        except (EOFError, KeyboardInterrupt):
            sys.exit(0)


def one() -> None:
    beat("1. THE PROBLEM IS IN THE REFERENCE PANELS THEMSELVES")
    print("""
  Most genomic tools - polygenic risk scores, imputation panels,
  pharmacogenomic guidelines - are built on reference panels.

  Here is what those panels call "South Asian":
""")
    from app.sources.ensembl import SAS_SUBPOPS
    for code, label in SAS_SUBPOPS.items():
        print(f"     {code}    {label}")
    print("""
  Not one of these cohorts was sampled in India.
  Houston. Lahore. Bangladesh. The UK.

  Meanwhile the India-sampled resources do exist and are public:
""")
    for key in ("indigen", "csir_alu"):
        c = COHORTS[key]
        print(f"     {c['name']:<24} {c['n_genomes']:>6,} genomes")
    print("""
  So the question this tool answers is:
  for a given variant or gene, does that difference actually matter?
""")


def two() -> dict:
    beat("2. THE HEADLINE QUERY  -  rs1799853 (CYP2C9*2), warfarin metabolism")
    result = service.lookup("rs1799853")
    print_result(result)
    return result


def _proxy_errors() -> list[tuple[str, float, str | None]]:
    """(query, proxy_error, gene) for every generated example that has one."""
    index = BASE_DIR / "results" / "index.json"
    if not index.exists():
        return []
    try:
        rows = json.loads(index.read_text(encoding="utf-8"))
    except Exception:
        return []

    out = []
    for r in rows:
        err = r.get("proxy_error")
        if err is None:
            continue
        gene = None
        result_file = BASE_DIR / "results" / (r.get("file") or "")
        if result_file.exists():
            try:
                saved = json.loads(result_file.read_text(encoding="utf-8"))
                gene = saved.get("gene_symbol")
            except Exception:
                pass
        out.append((r["query"], err, gene))
    return out


def three(result: dict) -> None:
    beat("3. THE MEASUREMENT THAT MATTERS")
    a = result["assessment"]
    fc = a["frequencies_compared"]
    err = a.get("diaspora_proxy_relative_error")

    def f(x):
        return f"{x:.4f}" if isinstance(x, float) else "-"

    print(f"""
  If you had used 1000 Genomes "SAS" as a stand-in for Indian data -
  which is the standard move, and what most published work does:

     you would have said         {f(fc.get('diaspora_proxy_maf'))}
     Indian data actually says   {f(fc.get('india_sampled_maf'))}
     European ancestry says      {f(fc.get('european_ancestry_maf'))}
""")
    if err is not None:
        print(f"     the proxy is off by         {err * 100:.0f}%\n")

    print("  Now the part that makes this worth building.\n")

    # Read the numbers from the generated examples rather than hardcoding them,
    # so a re-run can never leave the spoken claim contradicting the screen.
    rows = _proxy_errors()
    if rows:
        best = min(r[1] for r in rows)
        worst = max(r[1] for r in rows)
        others = sorted(r[1] for r in rows)[:-1]
        print(f"  Across the {len(rows)} pharmacogene variants in results\\, the proxy")
        print(f"  lands within {max(others) * 100:.0f}% of the India-sampled value "
              f"{len(others)} times out of {len(rows)}.\n")
        for query, err, gene in sorted(rows, key=lambda r: r[1]):
            print(f"     {query:<11}{('(' + gene + ')') if gene else '':<12}"
                  f"proxy error {err * 100:>3.0f}%")
        best_pct, worst_pct = f"{best * 100:.0f}%", f"{worst * 100:.0f}%"
        print(f"""
  The proxy is usually fine. That is exactly why it gets trusted by
  default - and then it fails silently on the one variant where it
  matters, with nothing in the output to flag which case you are in.

  You cannot tell the {best_pct} case from the {worst_pct} case without checking.
  Checking is what this automates.
""")
    else:
        print("""  Run '.\\run.ps1 -Examples' first to generate the comparison
  across several variants that this beat reads from.
""")


def four() -> None:
    beat("4. THE HONESTY CHECK  -  a down source is not a finding")
    print("""
  Suppose the IndiGen browser API goes down - as a PHP-backed service can,
  answering HTTP 200 with a stack trace and a JSON content type.

  A client that trusts the status code, or the content-type header, or
  "the request did not throw", records an empty result. That empty result
  reads as: "this variant is not present in Indian genomes."

  That is a false scientific claim, produced by an outage.

  So: four states, and only two of them are evidence.
""")
    eur = Frequency(source="1000G", population="EUR", label="EUR",
                    allele="T", af=0.1243, scope="global")
    broken = {
        "indigen": unavailable("IndiGen", "unreachable"),
        "indigen_vcf": unavailable("IndiGenomes local VCF", "not configured"),
        "1000genomes": ok("1000G", frequencies=[eur]),
    }
    cov = coverage_mod.summarise(broken)
    res = transferability.assess([eur], cov, query="rs1799853", query_type="rsid")

    print("     both Indian sources forced to fail, global data still present\n")
    print(f"     coverage : {cov['verdict']}")
    print(f"     label    : {res['label']}")
    print(f"     score    : {res['score']}")
    print(f"\n     {res['evidence'][0]}")

    assert res["label"] == "INSUFFICIENT_DATA"
    print("\n  It refuses to answer, instead of inventing one.")
    print("  That behaviour is pinned by a test, not by good intentions.")


def five() -> None:
    beat("5. WHAT A RESEARCHER ACTUALLY USES  -  the gene-level scan")
    print("""
  A gene has no single allele frequency, so no pooled score is produced -
  averaging 3,950 variants gives a number that describes nothing.

  Instead every catalogued variant is compared against its own
  European-ancestry frequency, and ranked by divergence.
""")
    result = service.lookup("CYP2C9", literature=False)
    gs = result["gene_scan"]
    print(f"     {gs['n_variants_in_catalogue']:,} variants catalogued")
    print(f"     {gs['n_with_india_frequency']:,} with an India-sampled frequency")
    print(f"     {gs['n_india_enriched']:,} common in India, near-absent in Europe\n")
    print(f"     {'variant':<18}{'rsID':<14}{'India':>8}{'Europe':>9}  region")
    for v in gs["top_divergent"][:8]:
        eur = (f"{v['maf_european_annotated']:.4f}"
               if v.get("maf_european_annotated") is not None else "       -")
        locus = f"{v['chrom']}:{v['pos']}"
        note = v.get("consequence") or v.get("region") or ""
        print(f"     {locus:<18}{(v['rsid'] or '-'):<14}"
              f"{v['maf_india']:>8.4f}{eur:>9}  {note[:22]}")
    print("""
  That is the shortlist a student designing a study on this gene would
  start from - and it took one request, not thousands.
""")


def main(argv=None) -> int:
    global _AUTO
    ap = argparse.ArgumentParser(prog="demo")
    ap.add_argument("--auto", action="store_true",
                    help="run straight through without pausing")
    args = ap.parse_args(argv)
    _AUTO = args.auto

    print(f"\n{BAR}")
    print("  BharatGenome  |  PS-H03  'Built on Someone Else's Genome'")
    print("  Population-aware representation & transferability lookup")
    print(BAR)

    one()
    result = two()
    three(result)
    four()
    five()

    print(f"\n{BAR}\n  {SAFETY_NOTE}\n{BAR}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
