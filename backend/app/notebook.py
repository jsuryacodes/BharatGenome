"""Interactive helpers for Jupyter.

Type a gene or variant in the notebook and get the whole assessment inline::

    from app.notebook import explore
    explore()                      # search box + button

    from app.notebook import report
    report("CYP2C9")               # one query, no widgets

    df = frequencies("rs1799853")  # the frequency table as a DataFrame
    scan = gene_table("CYP2C9")    # the per-variant scan as a DataFrame

Everything here calls ``app.service.lookup`` -- the same code path as the CLI,
the API and the scripted demo -- so the notebook can never drift from them.

``explore()`` needs ipywidgets. Without it, it falls back to a plain prompt
rather than failing, so the notebook still runs on a bare kernel.
"""

from __future__ import annotations

from typing import Any

from app import service
from app.config import SAFETY_NOTE

# Suggestions offered under the search box. All are pre-cached by `cli.warm`,
# so they answer instantly even with no network.
EXAMPLES = ["rs1799853", "rs1057910", "rs9923231", "rs4244285",
            "CYP2C9", "CYP2C19", "VKORC1", "MTHFR"]

_VERDICT_COLOUR = {
    "WELL_REPRESENTED": "#1a7f5a",
    "MODERATE_DIVERGENCE": "#c98a2b",
    "POORLY_TRANSFERABLE": "#b3261e",
    "INDIA_ENRICHED": "#7a3fb8",
    "ABSENT_FROM_INDIAN_PANELS": "#b3261e",
    "INSUFFICIENT_DATA": "#9aa0a6",
    "GENE_SCAN": "#3b6fb6",
}

_STATUS_MARK = {"ok": "+", "absent": "0", "unavailable": "!", "n/a": "."}


# --- data helpers ------------------------------------------------------------

def lookup(query: str, *, literature: bool = True) -> dict[str, Any]:
    """The raw result dict, for when you want to poke at it yourself."""
    return service.lookup(query, literature=literature)


def frequencies(query: str) -> Any:
    """Normalised frequency rows as a DataFrame, sorted India-first."""
    import pandas as pd

    rows = service.lookup(query, literature=False)["frequencies"]
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)[
        ["scope", "source", "population", "label", "allele", "af", "ac", "an",
         "sampled_in_india"]
    ]
    order = {"india": 0, "india_proxy": 1, "global": 2}
    return (df.assign(_o=df["scope"].map(order))
              .sort_values(["_o", "source", "population"])
              .drop(columns="_o")
              .reset_index(drop=True))


def gene_table(query: str, top_n: int = 15) -> Any:
    """The per-variant gene scan as a DataFrame. Empty for an rsID query."""
    import pandas as pd

    result = service.lookup(query, literature=False)
    scan = result.get("gene_scan")
    if not scan or not scan.get("top_divergent"):
        return pd.DataFrame()
    df = pd.DataFrame(scan["top_divergent"][:top_n])
    cols = [c for c in ["chrom", "pos", "rsid", "maf_india",
                        "maf_european_annotated", "fold_change_vs_european",
                        "european_status", "consequence", "region",
                        "india_enriched"] if c in df.columns]
    return df[cols]


# --- text report -------------------------------------------------------------

def report(query: str, *, literature: bool = True,
           result: dict[str, Any] | None = None) -> dict[str, Any]:
    """Print the full assessment for one query. Returns the result dict."""
    res = result if result is not None else service.lookup(
        query, literature=literature)
    a, cov = res["assessment"], res["coverage"]
    line = "-" * 70

    head = f"{res['query_type'].upper()}: {res['query']}"
    if res.get("gene_symbol") and res["gene_symbol"] != res["query"]:
        head += f"   (gene {res['gene_symbol']})"
    print("=" * 70)
    print(f"  {head}")
    print("=" * 70)

    print(f"\n  {a['label']}" +
          (f"   ({a['score']}/100)" if a["score"] is not None else ""))
    print(f"  {a['label_text']}")

    fc = a["frequencies_compared"]
    bars = [
        ("India-sampled", fc.get("india_sampled_maf"), fc.get("india_allele_number")),
        ("Diaspora proxy", fc.get("diaspora_proxy_maf"), fc.get("proxy_allele_number")),
        ("European ancestry", fc.get("european_ancestry_maf"),
         fc.get("european_allele_number")),
        ("Global panel", fc.get("global_maf"), None),
    ]
    if any(isinstance(v, float) for _, v, _ in bars):
        print(f"\n{line}\n  ALLELE FREQUENCY (MAF)\n{line}")
        for label, value, an in bars:
            if not isinstance(value, float):
                continue
            filled = int(round(value / max(
                v for _, v, _ in bars if isinstance(v, float)) * 34))
            print(f"  {label:<20}{'#' * filled}{'.' * (34 - filled)}  "
                  f"{value:.4f}" + (f"  (AN {an:,})" if an else ""))
        if a.get("diaspora_proxy_relative_error") is not None:
            print(f"\n  the diaspora proxy is off by "
                  f"{a['diaspora_proxy_relative_error'] * 100:.0f}%")

    print(f"\n{line}\n  SOURCES\n{line}")
    for name, src in res["sources"].items():
        mark = _STATUS_MARK.get(src["status"], "?")
        print(f"  [{mark}] {name:<15}{src['status']:<13}{src.get('reason') or ''}")
    print(f"\n  {cov['verdict']}")
    if cov["sources_failed"]:
        print(f"  NOT evidence: {', '.join(cov['sources_failed'])} could not be queried")

    print(f"\n{line}\n  HOW THIS WAS DECIDED\n{line}")
    for item in a["evidence"]:
        print(f"  - {item}")
    if a["signals"]:
        # Plain ASCII separators: report() is read in the Windows console too,
        # where cp1252 cannot encode a middle dot.
        print("\n  signals: " + ",  ".join(
            f"{s['signal']} ({s['weight']:+d})" for s in a["signals"]))

    scan = res.get("gene_scan")
    if scan and scan.get("top_divergent"):
        print(f"\n{line}\n  MOST DIVERGENT VARIANTS IN {scan.get('gene')}\n{line}")
        print(f"  {scan['n_variants_in_catalogue']:,} catalogued,  "
              f"{scan['n_india_enriched']} common in India, near-absent in Europe\n")
        print(f"  {'variant':<20}{'rsID':<14}{'India':>8}{'Europe':>9}   region")
        for v in scan["top_divergent"][:10]:
            eur = (f"{v['maf_european_annotated']:.4f}"
                   if v.get("maf_european_annotated") is not None else "       -")
            flag = " *" if v.get("india_enriched") else "  "
            locus = f"{v['chrom']}:{v['pos']}"
            note = v.get("consequence") or v.get("region") or ""
            print(f"  {locus[:19]:<20}{str(v.get('rsid') or '-'):<14}"
                  f"{v['maf_india']:>8.4f}{eur:>9}{flag}{note[:22]}")
        print("\n  * common in India, near-absent in European-ancestry data")

    lit = res.get("literature")
    if lit and lit.get("papers"):
        print(f"\n{line}\n  LITERATURE ({len(lit['papers'])})\n{line}")
        for p in lit["papers"]:
            tags = ("[IN]" if p["india_relevant"] else "    ") + \
                   ("[TR]" if p["transferability_relevant"] else "    ") + \
                   ("[OA]" if p["open_access"] else "    ")
            print(f"  {tags} {p['title'][:74]}")
            print(f"       {p.get('journal')}, {p.get('year')} - {p['url']}")

    print(f"\n  completed in {res['elapsed_seconds']}s")
    print(f"\n  {SAFETY_NOTE}\n")
    return res


# --- rich HTML rendering (used by the widget) --------------------------------

def _html(res: dict[str, Any]) -> str:
    from html import escape

    a, cov = res["assessment"], res["coverage"]
    fc = a["frequencies_compared"]
    colour = _VERDICT_COLOUR.get(a["label"], "#6b7280")

    head = escape(res["query"])
    if res.get("gene_symbol") and res["gene_symbol"] != res["query"]:
        head += (" <span style='color:#6b7280;font-weight:400'>· "
                 f"{escape(res['gene_symbol'])}</span>")

    score = (f"<span style='float:right'>{a['score']}/100</span>"
             if a["score"] is not None else "")
    out = [f"""
    <div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:780px">
      <div style="border:1px solid #e3e1dc;border-radius:10px;padding:16px;
        margin-bottom:12px">
        <div style="font-size:19px;font-weight:600;color:{colour}">
          {escape(a['label'].replace('_', ' '))}
          {score}
        </div>
        <div style="color:#6b7280;font-size:13.5px;margin-top:3px">
          {escape(a['label_text'])}</div>
        <div style="color:#6b7280;font-size:13px;margin-top:6px">
          {res['query_type']}: <b>{head}</b></div>
      </div>"""]

    bars = [
        ("India-sampled", "GenomeIndia / IndiGen", fc.get("india_sampled_maf"),
         "#1a7f5a"),
        ("Diaspora proxy", "1000G / gnomAD SAS", fc.get("diaspora_proxy_maf"),
         "#c98a2b"),
        ("European ancestry", "EUR / NFE", fc.get("european_ancestry_maf"), "#7b8794"),
        ("Global panel", "", fc.get("global_maf"), "#b9bec6"),
    ]
    bars = [b for b in bars if isinstance(b[2], float)]
    if bars:
        top = max(b[2] for b in bars)
        out.append("<div style='border:1px solid #e3e1dc;border-radius:10px;"
                   "padding:16px;margin-bottom:12px'>"
                   "<div style='font-size:11px;letter-spacing:.08em;color:#6b7280;"
                   "text-transform:uppercase;margin-bottom:12px'>"
                   "Allele frequency (MAF)</div>")
        for label, sub, value, col in bars:
            pct = value / top * 100
            out.append(f"""
              <div style="display:flex;align-items:center;gap:10px;margin-bottom:8px">
                <div style="width:150px;font-size:13px">{escape(label)}
                  <div style="color:#6b7280;font-size:11px">{escape(sub)}</div></div>
                <div style="flex:1;background:#f0efec;border-radius:4px;height:20px">
                  <div style="width:{pct:.1f}%;background:{col};height:100%;
                    border-radius:4px"></div></div>
                <div style="width:74px;text-align:right;
                  font-family:ui-monospace,Consolas,monospace;
                  font-size:13px">{value:.4f}</div>
              </div>""")
        err = a.get("diaspora_proxy_relative_error")
        if err is not None:
            strong = err >= 0.5
            out.append(f"""
              <div style="margin-top:12px;padding:11px 13px;border-radius:8px;
                font-size:13.5px;
                background:{'#fdecea' if strong else '#fdf6e8'};
                border:1px solid {'#f3c9c5' if strong else '#f0dcb4'};
                color:{'#8c211a' if strong else '#6b4e12'}">
                Using the diaspora proxy instead of India-sampled data would have been
                <b>off by {err * 100:.0f}%</b>.
              </div>""")
        out.append("</div>")

    chips = []
    for name, src in res["sources"].items():
        col = {"ok": "#1a7f5a", "absent": "#c98a2b",
               "unavailable": "#b3261e", "n/a": "#b9bec6"}.get(src["status"], "#999")
        border = "#f3c9c5" if src["status"] == "unavailable" else "#e3e1dc"
        chips.append(
            f"<span style='display:inline-block;padding:5px 10px;margin:0 6px 6px 0;"
            f"border:1px solid {border};"
            f"border-radius:7px;font-size:12.5px'>"
            f"<span style='color:{col}'>●</span> {escape(name)} "
            f"<span style='color:#6b7280'>{escape(src['status'])}</span></span>")
    out.append("<div style='border:1px solid #e3e1dc;border-radius:10px;padding:16px;"
               "margin-bottom:12px'>"
               "<div style='font-size:11px;letter-spacing:.08em;color:#6b7280;"
               "text-transform:uppercase;margin-bottom:10px'>Sources queried</div>"
               + "".join(chips) +
               "<div style='font-size:13px;color:#6b7280;margin-top:8px'>"
               f"{escape(cov['verdict'])}")
    if cov["sources_failed"]:
        out.append(f"<br><b style='color:#b3261e'>Not evidence:</b> "
                   f"{escape(', '.join(cov['sources_failed']))} could not be queried, "
                   f"so it contributes nothing to this conclusion.")
    out.append("</div></div>")

    out.append("<div style='border:1px solid #e3e1dc;border-radius:10px;padding:16px'>"
               "<div style='font-size:11px;letter-spacing:.08em;color:#6b7280;"
               "text-transform:uppercase;margin-bottom:10px'>How this was decided</div>"
               + (f"<div style='font-size:13px;color:#6b7280;margin-bottom:9px'>"
                  f"{escape(a.get('cohort_basis') or '')}</div>"
                  if a.get("cohort_basis") else "") + "<ul "
               "style='margin:0;padding-left:18px;font-size:13.5px'>")
    for item in a["evidence"]:
        out.append(f"<li style='margin-bottom:5px'>{escape(item)}</li>")
    out.append("</ul></div></div>")
    return "".join(out)


# --- the widget --------------------------------------------------------------

def explore(default: str = "CYP2C9", *, literature: bool = True) -> None:
    """A search box and button. Type a gene or rsID, press Enter or click.

    Falls back to a plain input() prompt when ipywidgets is unavailable.
    """
    try:
        import ipywidgets as widgets
        from IPython.display import HTML, clear_output, display
    except ImportError:
        print("ipywidgets not installed - falling back to a plain prompt.")
        print("Install it with:  pip install ipywidgets\n")
        while True:
            q = input("query (blank to stop) > ").strip()
            if not q:
                return
            report(q, literature=literature)

    box = widgets.Text(
        value=default, placeholder="CYP2C9  ·  rs1799853  ·  chr10:94938000-94942500",
        description="Query:", layout=widgets.Layout(width="520px"),
        style={"description_width": "60px"})
    button = widgets.Button(description="Analyse", button_style="",
                            layout=widgets.Layout(width="110px"))
    lit_box = widgets.Checkbox(value=literature, description="literature",
                               indent=False, layout=widgets.Layout(width="110px"))
    output = widgets.Output()

    chips = []
    for name in EXAMPLES:
        chip = widgets.Button(description=name,
                              layout=widgets.Layout(width="102px", height="26px"))
        chip.style.font_size = "11px"
        chips.append(chip)

    def run(query: str) -> None:
        with output:
            clear_output(wait=True)
            print(f"querying {query} …")
            try:
                res = service.lookup(query.strip(), literature=lit_box.value)
            except Exception as exc:
                clear_output(wait=True)
                print(f"query failed: {type(exc).__name__}: {exc}")
                return
            clear_output(wait=True)
            display(HTML(_html(res)))

            scan = res.get("gene_scan")
            if scan and scan.get("top_divergent"):
                import pandas as pd
                print(f"\n{scan['n_variants_in_catalogue']:,} variants catalogued · "
                      f"{scan['n_india_enriched']} common in India, "
                      "near-absent in Europe")
                display(pd.DataFrame(scan["top_divergent"][:12])[
                    ["chrom", "pos", "rsid", "maf_india", "maf_european_annotated",
                     "fold_change_vs_european", "consequence", "india_enriched"]])

            lit = res.get("literature")
            if lit and lit.get("papers"):
                print(f"\nLiterature ({len(lit['papers'])}):")
                for p in lit["papers"]:
                    tags = ("[IN]" if p["india_relevant"] else "    ") + \
                           ("[TR]" if p["transferability_relevant"] else "    ")
                    print(f"  {tags} {p['title'][:72]}")
                    print(f"        {p.get('journal')}, {p.get('year')} — {p['url']}")

            print(f"\n{SAFETY_NOTE}")

    button.on_click(lambda _: run(box.value))

    # ipywidgets 8 dropped Text.on_submit; submit_value fires on Enter instead.
    if hasattr(box, "on_submit"):
        try:
            box.on_submit(lambda _: run(box.value))
        except Exception:
            pass
    box.continuous_update = False
    box.observe(lambda change: run(change["new"]) if change["new"] else None,
                names="value")

    def chip_click(chip: Any) -> None:
        box.value = chip.description
        run(chip.description)

    for chip in chips:
        chip.on_click(chip_click)

    display(widgets.VBox([
        widgets.HBox([box, button, lit_box]),
        widgets.HBox(chips[:4]),
        widgets.HBox(chips[4:]),
        output,
    ]))
    run(default)
