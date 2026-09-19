"""Orchestration: normalise -> cross-reference -> assess -> literature.

This is the end-to-end workflow PS-H03 asks for, in one place, so the FastAPI
routes, the CLI, the report builder and the notebook all run exactly the same
code path.

The first step is normalisation (app/normalize.py), and it is what makes the
rest work: every source here speaks a different dialect -- gnomAD wants
``chrom-pos-ref-alt``, Ensembl wants an rsID or a stable gene ID, IndiGen wants
an rsID or a gene symbol, PubMed wants the symbol and the protein change -- and
a user types whichever one their last paper printed. Resolving that once, up
front, is the difference between querying four databases and failing to parse
one string four times.

The India-sampled side is CSIR IndiGen (the browser API, plus the Alu-insertion
callset shipped with the repository). The global side is 1000 Genomes through
the Ensembl REST API, with gnomAD as a secondary cross-reference. A gene is
answered on both sides: Ensembl's overlap endpoint establishes which variants
the global catalogue holds inside it, and the batch variation endpoint attaches
live 1000 Genomes frequencies to the ones the Indian catalogue ranked highest.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FuturesTimeout
from typing import Any

from app import normalize as normalize_mod
from app.analysis import coverage as coverage_mod
from app.analysis import gene_scan as gene_scan_mod
from app.analysis import transferability
from app.config import HEALTH_DEADLINE, SAFETY_NOTE, VCF_FILE_PATH
from app.sources import (
    csir,
    ensembl,
    gnomad,
    indigen,
    mygene,
    pubmed,
    recoder,
)
from app.sources.base import Frequency, SourceResult, not_applicable

MAX_VARIANTS_IN_RESPONSE = 200

#: How many of a gene's ranked variants are cross-referenced live against 1000
#: Genomes. The ranking is by India-vs-Europe gap, so the shortlist is exactly
#: the set a reader is shown; fetching the whole catalogue would cost hundreds
#: of requests to annotate rows nobody sees.
MAX_LIVE_GENE_VARIANTS = 60

#: The network work each query kind actually does, in the order the pipeline
#: completes it. Sources that only answer "not applicable" for a kind cost
#: nothing and are left out, so the step count matches what the user waits for.
_SOURCE_STEPS: dict[str, tuple[str, ...]] = {
    "rsid": ("1000genomes", "gnomad", "indigen", "csir_alu"),
    "variant": ("1000genomes", "gnomad", "indigen", "csir_alu"),
    # A gene asks Ensembl twice: once for the gene record, and once for the
    # variants overlapping it, which is what gives the gene a global column.
    "gene": ("ensembl_gene", "indigen", "csir_alu", "1000genomes"),
    "region": ("csir_alu",),
}

#: What each kind is called in the progress label the page shows.
_KIND_PHRASE = {"rsid": "an rsID", "variant": "a variant",
                "gene": "a gene symbol", "region": "a region"}


class Progress:
    """Reports each pipeline step to a sink at the moment it finishes.

    The Explore page's progress bar is driven by this, so the same rule the
    rest of the service follows applies here: nothing is estimated. An event
    means that step is done, and the bar moves only because work completed --
    never on a timer. Without a sink every call is a no-op, which is the path
    /lookup, the CLI and the notebook take.
    """

    def __init__(self, sink: Callable[[dict[str, Any]], None] | None = None) -> None:
        self._sink = sink
        self.total = 0
        self.done = 0

    def step(self, label: str) -> None:
        self.done += 1
        if self._sink is not None:
            # A drifted count must never report more than 100% complete.
            self._sink({"label": label, "done": self.done,
                        "total": max(self.total, self.done)})

    def source(self, key: str) -> None:
        """One source has answered -- including by declining to."""
        self.step(f"{SOURCE_LABELS.get(key, key)} answered")


def classify(query: str) -> str:
    """The query kind, resolved over the network.

    Kept as a named function because the CLI and the notebook call it, but it
    is now a thin wrapper: deciding what a string *is* needs Ensembl and
    MyGene, not a regex over the raw text.
    """
    return normalize_mod.normalize(query).kind


def _variant_sources(nq: normalize_mod.NormalizedQuery,
                     progress: Progress) -> dict[str, SourceResult]:
    """Cross-reference one variant across every resource that can answer."""
    sources: dict[str, SourceResult] = {}
    rsid = nq.rsid

    # IndiGen takes an rsID or 'chr:pos:ref:alt'; without an rsID the coordinate
    # form is the only thing it accepts.
    indigen_term = rsid
    if not indigen_term and nq.chrom and nq.pos and nq.ref and nq.alt:
        indigen_term = f"chr{nq.chrom}:{nq.pos}:{nq.ref}:{nq.alt}"

    # These are independent and all of them are slow network calls. Running
    # them concurrently is what keeps a cold query inside a demo's patience.
    with ThreadPoolExecutor(max_workers=4) as pool:
        f_ens = pool.submit(ensembl.variant, rsid) if rsid else None
        f_gno = pool.submit(gnomad.variant, rsid or "",
                            variant_id=None if rsid else nq.vcf_string)
        f_ind = pool.submit(indigen.query, indigen_term) if indigen_term else None
        f_vep = pool.submit(ensembl.gene_for_rsid, rsid) if rsid else None

        sources["1000genomes"] = f_ens.result() if f_ens else not_applicable(
            ensembl.SOURCE,
            "the Ensembl variation endpoint is keyed on an rsID, and this "
            "variant has none in dbSNP")
        progress.source("1000genomes")
        sources["gnomad"] = f_gno.result()
        progress.source("gnomad")
        sources["indigen"] = f_ind.result() if f_ind else not_applicable(
            indigen.SOURCE,
            "IndiGen takes an rsID, a gene symbol or chr:pos:ref:alt, and "
            "neither an rsID nor full coordinates were resolved")
        progress.source("indigen")
        vep_symbol = f_vep.result() if f_vep else None

    # A multi-allelic rsID was pinned to one ALT before any source was asked,
    # and neither the recoder's ordering nor dbSNP's allele_string identifies
    # which ALT the data is about: rs1799853 is "C/A/T" in dbSNP, yet every
    # cohort that answers reports C and T and none of them reports A. Left
    # alone, the report's header describes p.Arg144Ser while the frequency
    # table beneath it describes p.Arg144Cys.
    #
    # So the tie-break is the only one that cannot be wrong: pin to the ALT the
    # sources actually carry a frequency for.
    ens = sources["1000genomes"]
    observed = {
        f.allele for src in sources.values() for f in src.frequencies
        if f.af is not None and f.allele
    }
    if observed:
        for candidate in (a.get("allele") for a in nq.alternate_alleles):
            if candidate and candidate in observed and candidate != nq.ref:
                nq.prefer_allele(candidate)
                break

    chrom, pos = nq.chrom, nq.pos
    if (chrom is None or pos is None) and ens.data.get("mappings"):
        m = ens.data["mappings"][0]
        chrom, pos = m.get("chrom"), m.get("pos")
    # gnomAD can supply coordinates when nothing else could.
    if (chrom is None or pos is None) and sources["gnomad"].status == "ok":
        chrom = sources["gnomad"].data.get("chrom")
        pos = sources["gnomad"].data.get("pos")

    # A multi-allelic site has several gnomAD variants behind one rsID, and
    # gnomAD declines to guess. Now that the alleles are known, ask again by
    # variant_id instead of losing the source.
    if sources["gnomad"].data.get("ambiguous_rsid") and chrom and pos:
        ref, alt = nq.ref, nq.alt
        if not (ref and alt) and ens.data.get("mappings"):
            alleles = (ens.data["mappings"][0].get("alleles") or "").split("/")
            ref = ref or (alleles[0] if alleles else None)
            alt = alt or ens.data.get("alt_allele")
        if ref and alt:
            retry = gnomad.variant(rsid or "",
                                   variant_id=f"{chrom}-{pos}-{ref}-{alt}")
            if retry.status == "ok":
                retry.data["resolved_from_ambiguous_rsid"] = True
                sources["gnomad"] = retry

    # The CSIR callset holds Alu insertions only, so for an SNV it reports n/a
    # rather than absent -- and reports a neighbouring insertion where there is
    # one, because a common MEI beside the queried site is a real confounder
    # for imputation at that locus.
    sources["csir_alu"] = csir.for_variant(chrom, pos)
    progress.source("csir_alu")
    if VCF_FILE_PATH and rsid:
        sources["indigen_vcf"] = indigen.local_vcf(rsid)
        progress.source("indigen_vcf")

    if not nq.gene_symbol:
        if vep_symbol:
            nq.gene_symbol = vep_symbol
        elif sources["indigen"].status == "ok":
            variants = sources["indigen"].data.get("variants") or []
            if variants:
                raw = str(variants[0].get("gene") or "")
                nq.gene_symbol = raw.split(";")[0] or None
    if nq.gene_symbol and nq.gene_symbol not in nq.literature_terms:
        nq.literature_terms.append(nq.gene_symbol)

    nq.chrom, nq.pos = chrom or nq.chrom, pos or nq.pos
    return sources


def _region_sources(nq: normalize_mod.NormalizedQuery,
                    progress: Progress) -> dict[str, SourceResult]:
    alu = csir.by_region(nq.chrom, nq.start, nq.end)
    progress.source("csir_alu")
    return {
        "csir_alu": alu,
        "indigen": not_applicable(
            indigen.SOURCE,
            "the IndiGen browser API takes an rsID, a gene symbol or a single "
            "chr:pos:ref:alt variant, not a range"),
        "1000genomes": not_applicable(
            ensembl.SOURCE,
            "the Ensembl overlap endpoint is keyed on a stable gene ID; query "
            "a gene symbol for the catalogue, or an rsID for frequencies"),
        "gnomad": not_applicable(
            gnomad.SOURCE, "no region-level allele-frequency endpoint; "
                           "re-query individual rsIDs"),
    }


def _gene_sources(nq: normalize_mod.NormalizedQuery,
                  progress: Progress) -> dict[str, SourceResult]:
    symbol = nq.gene_symbol or nq.canonical
    sources: dict[str, SourceResult] = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        f_eg = pool.submit(ensembl.gene, symbol)
        f_in = pool.submit(indigen.query, symbol)
        # MyGene already supplied GRCh38 coordinates during normalisation, so
        # the mobile-element callset can be scanned across the whole gene body.
        f_cs = pool.submit(csir.by_region, nq.chrom, nq.start, nq.end)
        sources["ensembl_gene"] = f_eg.result()
        progress.source("ensembl_gene")
        sources["indigen"] = f_in.result()
        progress.source("indigen")
        sources["csir_alu"] = f_cs.result()
        progress.source("csir_alu")

    # Ensembl's coordinates are authoritative where MyGene had none.
    eg = sources["ensembl_gene"]
    if eg.status == "ok" and not nq.start:
        nq.chrom = nq.chrom or eg.data.get("chrom")
        nq.start, nq.end = eg.data.get("start"), eg.data.get("end")

    # The global side of a gene. /overlap/id needs the stable gene ID, which is
    # exactly what the lookup above just resolved; without it there is nothing
    # to ask, and saying so is not the same as saying the gene has no global
    # data.
    ensembl_gene_id = eg.data.get("ensembl_id") if eg.status == "ok" else None
    if ensembl_gene_id:
        sources["1000genomes"] = ensembl.gene_variations(
            str(ensembl_gene_id), symbol)
    else:
        sources["1000genomes"] = not_applicable(
            ensembl.SOURCE,
            f"the Ensembl overlap endpoint is keyed on a stable gene ID and "
            f"'{symbol}' did not resolve to one")
    progress.source("1000genomes")

    sources["gnomad"] = not_applicable(
        gnomad.SOURCE,
        "no gene-level allele-frequency endpoint; the per-variant rows below "
        "are cross-referenced against 1000 Genomes instead")
    return sources


def _lead_variant_sources(lead: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Live global frequencies for the variant that heads a gene scan.

    The scan compares against European figures annotated inside the IndiGen
    record. That is enough to rank, but a reader looking at the gene's headline
    variant should see the live cohorts too, so this one variant is
    cross-referenced for real: 1000 Genomes via Ensembl, and gnomAD by exact
    variant_id, which cannot pick the wrong ALT at a multi-allelic site.
    """
    rsid = str(lead["rsid"])
    chrom = str(lead.get("chrom") or "").removeprefix("chr")
    # The scan only makes an SNV the lead, so REF/ALT form a gnomAD variant_id.
    variant_id = f"{chrom}-{lead.get('pos')}-{lead.get('ref')}-{lead.get('alt')}"
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_ens = pool.submit(ensembl.variant, rsid)
        f_gno = pool.submit(gnomad.variant, rsid, variant_id=variant_id)
        return {"1000genomes": f_ens.result().as_dict(),
                "gnomad": f_gno.result().as_dict()}


#: The 1000 Genomes rows a gene's comparison table reads, and the key each is
#: written under on the scan record.
_GENE_XREF_POPS = (("ALL", "af_1000g_all"), ("EUR", "af_1000g_eur"),
                   ("SAS", "af_1000g_sas"))


def _allele_frequency(freqs: list[Frequency], population: str,
                      alt: str) -> float | None:
    """`alt`'s frequency in one 1000 Genomes population, or None if unknown.

    Ensembl lists only the alleles a population actually carries. When the ones
    it does list already account for the whole cohort, the ALT was observed
    zero times there -- which is a measurement, not a gap. Anything else stays
    None rather than being rounded down to a zero nobody measured.
    """
    rows = [f for f in freqs if f.population == population and f.af is not None]
    if not rows:
        return None
    for f in rows:
        if f.allele == alt:
            return f.af
    return 0.0 if sum(f.af or 0.0 for f in rows) >= 0.999 else None


def _cross_reference_gene(scan: dict[str, Any],
                          ensembl_src: SourceResult) -> dict[str, Any]:
    """Attach live 1000 Genomes frequencies to the variants a gene scan ranked.

    The scan ranks on the European figure annotated inside each IndiGen record,
    which is what makes a whole gene affordable in one request. That annotation
    is a static ANNOVAR column, though, and the rows a reader actually sees
    deserve the live cohort. So the shortlist -- the ranked rows, the
    protein-altering ones, the India-enriched ones and the lead -- is fetched
    from Ensembl in one batch and written onto each record.

    Only variants Ensembl places inside this gene are asked for, so the
    ``/overlap/id`` catalogue and the frequencies always describe the same
    locus. A variant the batch does not answer for keeps its annotated figure
    and is left marked as not cross-referenced; nothing is invented.
    """
    shown: list[dict[str, Any]] = []
    seen: set[int] = set()
    for group in ("top_divergent", "protein_altering_divergent", "india_enriched"):
        for row in scan.get(group) or []:
            if id(row) not in seen:
                seen.add(id(row))
                shown.append(row)
    lead = scan.get("lead_variant")
    if lead is not None and id(lead) not in seen:
        shown.append(lead)

    in_ensembl = set(ensembl_src.data.get("rsids") or [])
    wanted = [r["rsid"] for r in shown
              if r.get("rsid") and (not in_ensembl or r["rsid"] in in_ensembl)]
    if not wanted:
        return {"n_cross_referenced": 0, "n_requested": 0}

    fetched = ensembl.variants(wanted[:MAX_LIVE_GENE_VARIANTS])
    n_done = 0
    for row in shown:
        freqs = fetched.get(str(row.get("rsid") or ""))
        alt = str(row.get("alt") or "")
        if not freqs or not alt:
            row["cross_referenced_1000g"] = False
            continue
        values = {key: _allele_frequency(freqs, pop, alt)
                  for pop, key in _GENE_XREF_POPS}
        row.update(values)
        row["cross_referenced_1000g"] = any(v is not None for v in values.values())
        n_done += int(row["cross_referenced_1000g"])

        # A live South Asian figure supersedes the annotated one, so the
        # India-vs-diaspora warning is recomputed rather than left standing on
        # a static column the live data has just contradicted.
        india_af, live_sas = row.get("af_india"), values["af_1000g_sas"]
        if india_af is not None and live_sas is not None:
            check = gene_scan_mod.diaspora_check(
                float(india_af), live_sas, "1000 Genomes SAS")
            row["diaspora_check"] = check
            if check is None:
                row.pop("diaspora_check", None)

    return {"n_cross_referenced": n_done,
            "n_requested": len(wanted[:MAX_LIVE_GENE_VARIANTS])}


def lookup(query: str, *, literature: bool = True,
           max_papers: int = 8, fulltext: bool = True,
           on_progress: Callable[[dict[str, Any]], None] | None = None,
           ) -> dict[str, Any]:
    """Run the pipeline. `on_progress` receives one event per completed step.

    The step total is only knowable once normalisation has said what the query
    is, because a gene, a variant and a region each query a different set of
    sources. So the first event carries both the total and the first completed
    step, and a caller with nothing to show before that has genuinely made no
    measurable progress yet.
    """
    progress = Progress(on_progress)
    started = time.time()
    nq = normalize_mod.normalize(query)
    progress.total = (
        1                                                    # normalisation
        + len(_SOURCE_STEPS.get(nq.kind, _SOURCE_STEPS["gene"]))
        + (1 if nq.kind in ("rsid", "variant") and VCF_FILE_PATH and nq.rsid else 0)
        + 2                                                  # coverage, assessment
        # gene scan, the live cross-reference of its ranked rows, then the
        # cross-reference of the variant it leads with
        + (3 if nq.kind in ("gene", "region") else 0)
        + (1 if literature else 0)
    )
    progress.step(f"Query resolved as {_KIND_PHRASE.get(nq.kind, nq.kind)}")

    out: dict[str, Any] = {
        "query": nq.raw,
        "query_type": nq.kind,
        "normalized": nq.as_dict(),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "assembly": "GRCh38 / hg38 across all sources (no liftover applied)",
        "safety": SAFETY_NOTE,
    }

    if nq.kind in ("rsid", "variant"):
        sources = _variant_sources(nq, progress)
    elif nq.kind == "region":
        sources = _region_sources(nq, progress)
    else:
        sources = _gene_sources(nq, progress)

    out["gene_symbol"] = nq.gene_symbol
    if nq.kind == "region" or (nq.kind == "gene" and nq.start):
        out["position"] = {"chrom": nq.chrom, "start": nq.start, "end": nq.end}
    elif nq.chrom:
        out["position"] = {"chrom": nq.chrom, "pos": nq.pos}
    else:
        out["position"] = None
    # Normalisation may only learn the gene symbol and coordinates once the
    # sources have answered, so the record is refreshed rather than left stale.
    out["normalized"] = nq.as_dict()

    # Sources keep their full catalogue in memory so the scan sees everything;
    # the response carries a sample, with the true count alongside it. The
    # Ensembl overlap list is identifiers only, and a large gene has tens of
    # thousands, so it is counted rather than shipped.
    out["sources"] = {}
    for name, src in sources.items():
        payload = src.as_dict()
        variants = payload.get("variants")
        if isinstance(variants, list) and len(variants) > MAX_VARIANTS_IN_RESPONSE:
            payload["variants"] = variants[:MAX_VARIANTS_IN_RESPONSE]
            payload["variants_truncated"] = True
            payload["variants_total"] = len(variants)
        rsids = payload.get("rsids")
        if isinstance(rsids, list):
            payload["rsids"] = rsids[:MAX_VARIANTS_IN_RESPONSE]
            payload["rsids_total"] = len(rsids)
        out["sources"][name] = payload

    all_freqs = [f for s in sources.values() for f in s.frequencies]
    out["frequencies"] = [f.as_dict() for f in all_freqs]

    cov = coverage_mod.summarise(sources)
    out["coverage"] = cov
    progress.step("Source coverage scored")

    out["assessment"] = transferability.assess(
        all_freqs, cov, query=nq.canonical, query_type=nq.kind
    )
    progress.step("Transferability assessed")

    # A gene or region is answered per variant, never as a pooled frequency.
    if nq.kind in ("gene", "region"):
        found = sources.get("indigen")
        catalogue: list[dict[str, Any]] = (
            list(found.data.get("variants") or [])
            if found and found.status == "ok" else []
        )
        scan = gene_scan_mod.scan(catalogue, gene=nq.gene_symbol or nq.canonical)
        out["gene_scan"] = scan
        progress.step("Gene catalogue scanned")

        # The rows a reader sees, cross-referenced against live 1000 Genomes.
        ens = sources.get("1000genomes")
        xref = {"n_cross_referenced": 0, "n_requested": 0}
        if ens is not None and ens.status == "ok":
            xref = _cross_reference_gene(scan, ens)
        scan["live_cross_reference"] = xref
        if "1000genomes" in out["sources"]:
            out["sources"]["1000genomes"].update(xref)
        # Counted either way, for the same reason the lead-variant step below
        # is: "cross-reference the ranked rows" completes whether or not the
        # batch had anything to fetch, and a total that changed mid-run would
        # send the bar backwards.
        progress.step(
            f"{xref['n_cross_referenced']} ranked variants cross-referenced "
            f"against 1000 Genomes" if xref["n_cross_referenced"]
            else "No ranked variant to cross-reference")

        out["assessment"]["gene_scan_note"] = (
            f"{scan['n_variants_in_catalogue']} catalogued variants scanned; "
            f"{scan['n_comparable_to_european']} had a European-ancestry "
            f"frequency to compare against, and {xref['n_cross_referenced']} "
            f"of the ranked rows were cross-referenced live against 1000 "
            f"Genomes."
        )
        lead = scan.get("lead_variant")
        if lead:
            out["lead_variant"] = {**lead, "sources": _lead_variant_sources(lead)}
        # Counted either way: the step is "cross-reference the lead variant",
        # and finding there is no lead to cross-reference completes it just as
        # much as fetching two cohorts does. Counting it only when a lead turns
        # up would mean a total that changes mid-run, and a bar that goes
        # backwards.
        progress.step("Lead variant cross-referenced" if lead
                      else "No lead variant to cross-reference")

    if literature:
        out["literature"] = pubmed.search(
            nq.canonical, gene=nq.gene_symbol, max_results=max_papers,
            terms=nq.literature_terms, fulltext=fulltext,
        )
        progress.step("Literature searched")

    out["elapsed_seconds"] = round(time.time() - started, 2)
    return out


#: Display names for every source key, used as the fallback when a health probe
#: times out before naming itself and as the label on each progress event.
SOURCE_LABELS = {
    "1000genomes": "Ensembl REST",
    "ensembl_gene": "Ensembl gene record",
    "indigen_vcf": "IndiGen local VCF",
    "gnomad": "gnomAD v4",
    "indigen": "IndiGen (CSIR-IGIB)",
    "csir_alu": "CSIR IndiGen mobile elements",
    "recoder": "Ensembl Variant Recoder",
    "mygene": "MyGene.info",
    "pubmed": "PubMed (NCBI E-utilities)",
}

#: Health probe -> the source key used in `sources`, `coverage` and COHORTS.
#: Clients join health to cohort provenance on this key; the human label is for
#: display only and carries the failure reason appended to it.
_HEALTH_PROBES = (
    ("1000genomes", ensembl.health),
    ("gnomad", gnomad.health),
    ("indigen", indigen.health),
    ("csir_alu", csir.health),
    ("recoder", recoder.health),
    ("mygene", mygene.health),
    ("pubmed", pubmed.health),
)

#: Probe keys that describe a *service* rather than a cohort: PubMed retrieves
#: literature, and the recoder and MyGene resolve identifiers. None of them
#: contributes a genome to any comparison, so none has a COHORTS entry. Every
#: other probe key must have one, because the frontend joins /api/health to
#: /api/cohorts on this key and a drifted key silently blanks that table.
NON_COHORT_HEALTH_KEYS = frozenset({"pubmed", "recoder", "mygene"})

#: Keys whose cohorts were sampled in India. Matching on the key rather than on
#: a substring of the label means a reworded label cannot silently make the
#: service believe no India-sampled source exists.
_INDIA_KEYS = frozenset({"indigen", "csir_alu"})


def health() -> dict[str, Any]:
    """Per-source reachability, probed concurrently under a hard deadline.

    Run one after another, these probes add up: a slow upstream and a down one
    together take longer than any sensible client timeout, and a completely
    working service ends up reported as offline because its health check did not
    answer. So every probe runs at once, each already bounded by
    HEALTH_TIMEOUT, and the whole call is capped by HEALTH_DEADLINE.

    A probe that misses the deadline is reported down with the reason stated.
    That is the correct reading: this endpoint answers "can I use this source
    right now?", and one that has not replied in ten seconds is not usable. It
    is a statement about reachability only, and never about whether a variant is
    present in that resource.
    """
    results: dict[str, tuple[bool, str]] = {}
    with ThreadPoolExecutor(max_workers=len(_HEALTH_PROBES)) as pool:
        futures = {pool.submit(fn): (key, fn) for key, fn in _HEALTH_PROBES}
        try:
            for future in as_completed(futures, timeout=HEALTH_DEADLINE):
                key, fn = futures[future]
                try:
                    ok, label = future.result()
                    results[key] = (bool(ok), label)
                except Exception as exc:
                    results[key] = (False, f"{fn.__module__}: {type(exc).__name__}")
        except FuturesTimeout:
            pass  # whatever has not landed is filled in as timed out below

        # Do not block teardown on a probe still waiting on a dead socket.
        for future in futures:
            future.cancel()

    checks = [
        {
            "key": key,
            "source": results.get(
                key,
                (False, f"{SOURCE_LABELS.get(key, key)} - did not respond within "
                        f"{HEALTH_DEADLINE}s"),
            )[1],
            "up": results.get(key, (False, ""))[0],
        }
        for key, _ in _HEALTH_PROBES
    ]

    india_up = any(c["up"] for c in checks if c["key"] in _INDIA_KEYS)
    return {
        "checks": checks,
        "all_up": all(c["up"] for c in checks),
        "india_sources_up": india_up,
        "note": (
            "A source that is down is reported as 'unavailable' in every result "
            "and is never converted into 'variant absent'."
            if not all(c["up"] for c in checks) else None
        ),
        "warning": (
            None if india_up else
            "No India-sampled source is reachable right now. Representation "
            "assessments will return INSUFFICIENT_DATA until one recovers."
        ),
        "safety": SAFETY_NOTE,
    }
