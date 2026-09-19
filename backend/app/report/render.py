"""Markdown rendering of a built report.

Markdown because it is what a researcher can paste into a manuscript draft, a
lab notebook or a GitHub issue without conversion, and because it degrades to
readable plain text.

Two rules govern the output. A section the model did not write says why it is
missing instead of vanishing -- a silently absent section reads as "nothing to
report", which is a different claim. And every table prints what was retrieved,
including the rows that came back empty, because "queried and absent" is a
finding and looks identical to "never queried" once it is dropped from a table.
"""

from __future__ import annotations

from typing import Any


def _fmt_af(value: Any) -> str:
    if value is None:
        return "--"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    # A frequency of 3e-05 is meaningful here and 0.0000 is not.
    return f"{number:.5f}" if number < 0.001 else f"{number:.4f}"


def _fmt_int(value: Any) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "--"


def _narrative(section: dict[str, Any]) -> str:
    if section.get("text"):
        model = section.get("model")
        attribution = f"_Written by {model}._\n\n" if model else ""
        return f"{attribution}{section['text']}\n"
    reason = section.get("reason") or "not generated"
    return (f"> This section was not generated: {reason}\n>\n"
            f"> The measured results elsewhere in this report are unaffected.\n")


def _table(headers: list[str], rows: list[list[str]]) -> str:
    if not rows:
        return "_No rows._\n"
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    out.extend("| " + " | ".join(r) + " |" for r in rows)
    return "\n".join(out) + "\n"


def to_markdown(report: dict[str, Any]) -> str:
    q = report["query"]
    head = report["headline"]
    data = report["data"]
    norm = q.get("normalised") or {}
    lines: list[str] = []
    add = lines.append

    add(f"# {report['title']}")
    add("")
    add(f"**Generated** {report['generated_at']}  ")
    add(f"**Assembly** {q.get('assembly')}  ")
    add(f"**Report version** {report['report_version']}")
    add("")
    add(f"> {report['safety']}")
    add("")

    # --- headline ------------------------------------------------------------
    add("## Assessment")
    add("")
    add(f"**{head.get('label')}** -- {head.get('label_text')}")
    add("")
    if head.get("score") is not None:
        add(f"- **Transferability score:** {head['score']} / 100")
    add(f"- **Coverage:** {head.get('coverage_verdict')}")
    if head.get("cohort_basis"):
        add(f"- **Cohort basis:** {head['cohort_basis']}")
    if head.get("score_meaning"):
        add(f"- **Score meaning:** {head['score_meaning']}")
    add("")

    # --- executive summary ---------------------------------------------------
    add("## Executive summary")
    add("")
    add(_narrative(report["sections"]["executive_summary"]))

    # --- what was searched ---------------------------------------------------
    add("## Query and normalisation")
    add("")
    add(f"- **As entered:** `{q.get('raw')}`")
    add(f"- **Resolved to:** `{norm.get('canonical') or q.get('raw')}` "
        f"({norm.get('kind') or q.get('type')})")
    if norm.get("rsid"):
        add(f"- **dbSNP:** {norm['rsid']}")
    if q.get("gene_symbol"):
        aliases = norm.get("gene_aliases") or []
        alias_text = f" (aliases: {', '.join(aliases[:8])})" if aliases else ""
        add(f"- **Gene:** {q['gene_symbol']}{alias_text}")
    if norm.get("chrom") and norm.get("pos"):
        ref, alt = norm.get("ref"), norm.get("alt")
        change = f" {ref}>{alt}" if ref and alt else ""
        add(f"- **Position:** chr{norm['chrom']}:{norm['pos']}{change} (GRCh38)")
    elif norm.get("region"):
        add(f"- **Region:** {norm['region']} (GRCh38)")
    for field, label in (("hgvs_genomic", "HGVS genomic"),
                         ("hgvs_coding", "HGVS coding"),
                         ("hgvs_protein", "HGVS protein")):
        values = norm.get(field) or []
        if values:
            add(f"- **{label}:** {', '.join(f'`{v}`' for v in values[:2])}")
    add("")
    if norm.get("notes"):
        add("Normalisation notes:")
        add("")
        for note in norm["notes"]:
            add(f"- {note}")
        add("")

    # --- sources -------------------------------------------------------------
    add("## Data sources queried")
    add("")
    add(_table(
        ["Source", "Scope", "Status", "Evidence?", "Cohort", "Detail"],
        [[
            str(row.get("source") or row.get("key")),
            "India-sampled" if row.get("sampled_in_india") else "Global / proxy",
            f"`{row.get('status')}`",
            "yes" if row.get("is_evidence") else "**no**",
            _fmt_int(row.get("cohort_size")) if row.get("cohort_size") else "--",
            (row.get("reason") or "")[:130] or "--",
        ] for row in data.get("sources", [])],
    ))
    add("A source marked `unavailable` or `n/a` was **not** queried "
        "successfully. It is never read as the variant being absent from that "
        "resource.")
    add("")

    # --- frequencies ---------------------------------------------------------
    add("## Allele frequencies")
    add("")
    rows = [r for r in data.get("frequencies", []) if r.get("af") is not None]
    # India-sampled rows first: they are the reason the report exists.
    rows.sort(key=lambda r: (not r.get("sampled_in_india"),
                             str(r.get("source")), str(r.get("population"))))
    add(_table(
        ["Source", "Population", "Allele", "AF", "AC", "AN", "Sampled in India"],
        [[
            str(r.get("source")),
            f"{r.get('population')} -- {r.get('label')}"[:60],
            str(r.get("allele") or "--"),
            _fmt_af(r.get("af")),
            _fmt_int(r.get("ac")) if r.get("ac") is not None else "--",
            _fmt_int(r.get("an")) if r.get("an") is not None else "--",
            "**yes**" if r.get("sampled_in_india") else "no",
        ] for r in rows[:60]],
    ))
    if len(rows) > 60:
        add(f"_{len(rows) - 60} further rows omitted; the full set is in the "
            f"JSON response._")
        add("")

    compared = (data.get("assessment") or {}).get("frequencies_compared") or {}
    if any(v is not None for v in compared.values()):
        add("### Compared values")
        add("")
        add(_table(
            ["Quantity", "MAF", "Allele number"],
            [
                ["India-sampled", _fmt_af(compared.get("india_sampled_maf")),
                 _fmt_int(compared.get("india_allele_number"))],
                ["European ancestry", _fmt_af(compared.get("european_ancestry_maf")),
                 _fmt_int(compared.get("european_allele_number"))],
                ["Diaspora South Asian (proxy)",
                 _fmt_af(compared.get("diaspora_proxy_maf")),
                 _fmt_int(compared.get("proxy_allele_number"))],
                ["Global panel", _fmt_af(compared.get("global_maf")), "--"],
            ],
        ))
        if compared.get("global_maf_basis"):
            add(f"_Global MAF basis: {compared['global_maf_basis']}._")
            add("")

    # --- comparison narrative ------------------------------------------------
    add("## Cross-database comparison")
    add("")
    add(_narrative(report["sections"]["comparison"]))

    # --- evidence ------------------------------------------------------------
    assessment = data.get("assessment") or {}
    if assessment.get("evidence"):
        add("### Computed evidence")
        add("")
        for item in assessment["evidence"]:
            add(f"- {item}")
        add("")
    if assessment.get("signals"):
        add("### Scoring signals")
        add("")
        add(_table(
            ["Signal", "Detail", "Weight"],
            [[str(s.get("signal")), str(s.get("detail")), str(s.get("weight"))]
             for s in assessment["signals"]],
        ))

    # --- gene scan -----------------------------------------------------------
    scan = data.get("gene_scan")
    if scan:
        add("## Per-variant scan")
        add("")
        add(f"- Variants in the India-sampled catalogue: "
            f"**{_fmt_int(scan.get('n_variants_in_catalogue'))}**")
        add(f"- With an India-sampled frequency: "
            f"**{_fmt_int(scan.get('n_with_india_frequency'))}**")
        add(f"- Comparable to a European-ancestry frequency: "
            f"**{_fmt_int(scan.get('n_comparable_to_european'))}**")
        add(f"- India-enriched: **{_fmt_int(scan.get('n_india_enriched'))}**")
        add("")
        if scan.get("top_divergent"):
            add("### Most divergent from European-ancestry frequency")
            add("")
            add(_table(
                ["Variant", "Position", "Consequence", "MAF India",
                 "MAF European", "Fold change"],
                [[
                    str(v.get("rsid") or f"{v.get('ref')}>{v.get('alt')}"),
                    f"chr{v.get('chrom')}:{v.get('pos')}",
                    str(v.get("consequence") or v.get("region") or "--")[:28],
                    _fmt_af(v.get("maf_india")),
                    (_fmt_af(v.get("maf_european_annotated"))
                     if v.get("maf_european_annotated") is not None
                     else f"_{v.get('european_status', 'not observed')}_"),
                    (f"{v['fold_change_vs_european']}x"
                     if v.get("fold_change_vs_european") else "--"),
                ] for v in scan["top_divergent"][:15]],
            ))
        if scan.get("caveat"):
            add(f"_{scan['caveat']}_")
            add("")

    # --- CSIR mobile elements ------------------------------------------------
    csir_info = data.get("csir_callset") or {}
    if csir_info.get("available"):
        add("## CSIR IndiGen mobile-element callset")
        add("")
        add(f"- Alu insertions genotyped: "
            f"**{_fmt_int(csir_info.get('n_variants'))}** across "
            f"**{_fmt_int(csir_info.get('n_samples'))}** Indian samples")
        add(f"- Common in India (AF >= {csir_info.get('common_threshold_af')}): "
            f"**{_fmt_int(csir_info.get('n_common_in_india'))}**")
        add(f"- {csir_info.get('frequency_derivation')}")
        add("")

        found = data.get("csir_variants") or []
        if found:
            add(f"### Insertions in this query's window ({len(found)})")
            add("")
            add(_table(
                ["Insertion", "Position", "Family", "Context", "AF (India)",
                 "AC", "AN", "Filter"],
                [[
                    str(v.get("id")),
                    f"chr{v.get('chrom')}:{v.get('pos')}",
                    str(v.get("me_family") or "--"),
                    str(v.get("genic_context") or "intergenic"),
                    _fmt_af(v.get("af")),
                    _fmt_int(v.get("ac")),
                    _fmt_int(v.get("an")),
                    str(v.get("filter") or "--"),
                ] for v in found[:20]],
            ))
            add("These frequencies are computed from Indian genotypes. Mobile "
                "elements are largely absent from the SNV-based panels that "
                "imputation and polygenic scores are built on, so for these "
                "variants the question is not whether a European frequency "
                "transfers but whether any global tool represents them at all.")
            add("")

    # --- literature ----------------------------------------------------------
    add("## Literature survey")
    add("")
    add(_narrative(report["sections"]["literature_survey"]))

    literature = data.get("literature") or {}
    papers = literature.get("papers") or []
    if papers:
        add("### References")
        add("")
        for i, paper in enumerate(papers, 1):
            authors = paper.get("authors") or []
            byline = authors[0] + " et al." if len(authors) > 1 else (
                authors[0] if authors else "")
            bits = [b for b in (byline, paper.get("journal"),
                                paper.get("year")) if b]
            flags = []
            if paper.get("india_relevant"):
                flags.append("India/South Asia")
            if paper.get("transferability_relevant"):
                flags.append("transferability")
            if paper.get("fulltext_available"):
                flags.append("full text read")
            elif paper.get("open_access"):
                flags.append("open access")
            suffix = f" _[{'; '.join(flags)}]_" if flags else ""
            doi = f" doi:{paper['doi']}" if paper.get("doi") else ""
            add(f"{i}. {paper.get('title')} — {', '.join(bits)}. "
                f"PMID [{paper.get('pmid')}]({paper.get('url')}).{doi}{suffix}")
        add("")
        add(f"_Search terms: {', '.join(literature.get('expanded_terms') or [])}. "
            f"Tiers: {', '.join(literature.get('tiers_searched') or [])}. "
            f"{literature.get('n_candidates_considered', 0)} candidates "
            f"considered, {len(papers)} returned._")
        add("")

    # --- methods and limits --------------------------------------------------
    add("## Methods")
    add("")
    for label, key in (("Query normalisation", "normalisation"),
                       ("Cross-reference", "cross_reference"),
                       ("Assessment", "assessment"),
                       ("Literature retrieval", "literature"),
                       ("Narrative", "narrative")):
        text = (report.get("methods") or {}).get(key)
        if text:
            add(f"**{label}.** {text}")
            add("")

    add("## Limitations")
    add("")
    for item in report.get("limitations", []):
        add(f"- {item}")
    add("")

    add("---")
    add("")
    add(f"_Pipeline completed in {report.get('pipeline_elapsed_seconds')}s; "
        f"full report in {report.get('elapsed_seconds')}s._")
    return "\n".join(lines)
