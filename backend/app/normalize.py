"""Query normalisation - the single front door for every user string.

The problem this solves
-----------------------
Before this module, a query was classified by two regexes: ``^rs\\d+$`` meant
rsID, ``^chrN:start-end$`` meant region, and *everything else* meant gene. So
``NM_000769.4:c.430C>T`` was sent to Ensembl and IndiGen as a gene
symbol, all three correctly failed to find a gene by that name, and the result
read as "this variant is in no database". It is in all of them; nobody asked.

Normalisation happens once, here, at the boundary:

    raw string
      -> syntactic classification (rsid / hgvs / spdi / vcf / region / gene)
      -> Ensembl Variant Recoder   for anything variant-shaped
      -> MyGene.info               for anything gene-shaped
      -> NormalizedQuery: canonical rsID, gene symbol, aliases, GRCh38
         coordinates, ref/alt, and every equivalent notation

Everything downstream is then queried with an identifier it actually speaks.

Two rules hold throughout, for the same reason they hold in the sources layer:

  * A normalisation that *fails* is reported as a failure. A recoder that is
    unreachable never downgrades a variant query into a gene query, because the
    gene query would then come back "not found" and read as evidence.
  * A normalisation that *changes* the query says so. Every rewrite lands in
    ``notes``, so a report can state which string was actually searched.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.sources import mygene, recoder

#: What the user's string turned out to be, once resolved.
#: rsid | variant | region | gene  -- the four things the pipeline can answer.
QueryKind = str

# --- syntactic shapes --------------------------------------------------------
# These only *route*; they never decide that something does not exist. A string
# matching none of them is still tried as a gene and then as a variant.

_RSID = re.compile(r"^rs\s*(\d+)$", re.I)
#: dbSNP's own exports sometimes carry the numeric id alone.
_BARE_DBSNP = re.compile(r"^(\d{4,12})$")
_REGION = re.compile(
    r"^(?:chr)?([\dXYMT]{1,2}|MT)\s*[:\-]\s*([\d,_]+)\s*(?:-|\.\.|_)\s*([\d,_]+)$",
    re.I,
)
#: chr10-94942290-C-T, 10:94942290:C:T, chr10 94942290 C T
_VCF_LIKE = re.compile(
    r"^(?:chr)?([\dXYMT]{1,2}|MT)[\s:\-_]+([\d,_]+)[\s:\-_]+([ACGTN]+)[\s:\-_>]+([ACGTN]+)$",
    re.I,
)
#: NM_000769.4:c.430C>T, ENST00000260682.8:c.430C>T, NC_000010.11:g.94942290C>T,
#: NP_000760.3:p.Arg144Cys, and the gene-relative CYP2C9:c.430C>T.
_HGVS = re.compile(r"^[A-Za-z0-9_.\-]+:[cgnmpr]\..+$")
#: NC_000010.11:94942289:C:T
_SPDI = re.compile(r"^[A-Za-z0-9_.]+:\d+:[ACGTN]*:[ACGTN]*$", re.I)
#: A plausible HGNC symbol. Deliberately permissive -- MyGene decides.
_GENE = re.compile(r"^[A-Za-z][A-Za-z0-9\-_.@]{0,29}$")

_CHROM_ALIASES = {"M": "MT", "MT": "MT"}


def _vcf_record(hyphenated: str) -> str:
    """'10-94942290-C-T' -> '10 94942290 . C T', the VCF line the recoder parses."""
    chrom, pos, ref, alt = hyphenated.split("-", 3)
    return f"{chrom} {pos} . {ref} {alt}"


def _clean_chrom(raw: str) -> str:
    c = raw.strip().upper().removeprefix("CHR")
    return _CHROM_ALIASES.get(c, c)


def _int(raw: str) -> int:
    return int(str(raw).replace(",", "").replace("_", ""))


@dataclass
class NormalizedQuery:
    """What the pipeline actually searches for, and how it got there."""

    raw: str
    #: rsid | variant | region | gene
    kind: QueryKind
    #: The string every source is keyed on. An rsID where one exists.
    canonical: str
    status: str = "ok"            # ok | ambiguous | unresolved
    rsid: str | None = None
    gene_symbol: str | None = None
    gene_aliases: list[str] = field(default_factory=list)
    gene_record: dict[str, Any] | None = None
    chrom: str | None = None
    pos: int | None = None
    start: int | None = None
    end: int | None = None
    ref: str | None = None
    alt: str | None = None
    hgvsg: list[str] = field(default_factory=list)
    hgvsc: list[str] = field(default_factory=list)
    hgvsp: list[str] = field(default_factory=list)
    spdi: list[str] = field(default_factory=list)
    vcf_string: str | None = None
    other_ids: list[str] = field(default_factory=list)
    #: Every ALT allele the recoder returned, when the input was multi-allelic.
    alternate_alleles: list[dict[str, Any]] = field(default_factory=list)
    #: Human-readable record of every rewrite and every thing that did not work.
    notes: list[str] = field(default_factory=list)
    #: Search terms for the literature step: symbol, aliases, protein change.
    literature_terms: list[str] = field(default_factory=list)
    assembly: str = "GRCh38"

    @property
    def region(self) -> str | None:
        if self.chrom and self.start and self.end:
            return f"chr{self.chrom}:{self.start}-{self.end}"
        return None

    def prefer_allele(self, alt: str | None) -> bool:
        """Re-pin a multi-allelic query onto the ALT the sources actually used.

        The recoder returns one block per ALT and no ordering that means
        anything, so normalisation has to pick one before any source has been
        asked. For rs1799853 that can land on C>A (p.Arg144Ser) while every
        frequency row that comes back is for C>T (p.Arg144Cys, CYP2C9*2) --
        a header describing a different amino-acid change from the table beneath
        it. dbSNP's own allele order, which Ensembl returns once the variant is
        fetched, is the tie-break; this applies it.

        Returns True when the selection changed.
        """
        if not alt or len(self.alternate_alleles) < 2 or alt == self.alt:
            return False
        match = next((a for a in self.alternate_alleles
                      if a.get("allele") == alt), None)
        if match is None:
            return False

        self.alt = match.get("alt") or alt
        self.ref = match.get("ref") or self.ref
        self.chrom = match.get("chrom") or self.chrom
        self.pos = match.get("pos") or self.pos
        self.hgvsg = match.get("hgvsg") or []
        self.hgvsc = match.get("hgvsc") or []
        self.hgvsp = match.get("hgvsp") or []
        self.spdi = match.get("spdi") or []
        vcf = match.get("vcf_string") or []
        self.vcf_string = vcf[0] if vcf else self.vcf_string
        if self.pos:
            self.start = self.end = self.pos

        protein = self.hgvsp[0].split(":")[-1] if self.hgvsp else None
        if protein and protein not in self.literature_terms:
            self.literature_terms.append(protein)

        self.notes.append(
            f"Pinned to the ALT allele '{alt}': of the alleles this variant "
            f"recodes to, it is the one the cohorts below actually report a "
            f"frequency for."
        )
        return True

    def as_dict(self) -> dict[str, Any]:
        return {
            "raw": self.raw,
            "kind": self.kind,
            "canonical": self.canonical,
            "status": self.status,
            "rsid": self.rsid,
            "gene_symbol": self.gene_symbol,
            "gene_aliases": self.gene_aliases,
            "gene": self.gene_record,
            "chrom": self.chrom,
            "pos": self.pos,
            "start": self.start,
            "end": self.end,
            "ref": self.ref,
            "alt": self.alt,
            "hgvs_genomic": self.hgvsg[:3],
            "hgvs_coding": self.hgvsc[:3],
            "hgvs_protein": self.hgvsp[:3],
            "spdi": self.spdi[:3],
            "vcf_string": self.vcf_string,
            "other_ids": self.other_ids,
            "alternate_alleles": self.alternate_alleles,
            "region": self.region,
            "assembly": self.assembly,
            "literature_terms": self.literature_terms,
            "notes": self.notes,
        }


def classify(raw: str) -> str:
    """The *syntactic* shape of a string, before any network call."""
    q = raw.strip()
    if _RSID.match(q):
        return "rsid"
    if _REGION.match(q):
        return "region"
    if _VCF_LIKE.match(q):
        return "vcf"
    if _SPDI.match(q):
        return "spdi"
    if _HGVS.match(q):
        return "hgvs"
    if _BARE_DBSNP.match(q):
        return "bare_dbsnp"
    if _GENE.match(q):
        return "gene"
    return "unknown"


def _apply_recoded(nq: NormalizedQuery, alleles: list[recoder.RecodedAllele]) -> None:
    """Fold a recoder result into the normalised query."""
    # Ensembl does not guarantee a stable order across responses for a
    # multi-allelic site, and an unstable choice here would silently change
    # which ALT a whole report is about between two runs of the same query.
    # Sorting makes the pick reproducible; the ambiguity itself is reported
    # below and every allele is carried in `alternate_alleles` regardless.
    alleles = sorted(alleles, key=lambda a: a.allele)
    # Prefer an allele that actually carries an rsID: a novel ALT at the same
    # site has none, and keying the pipeline on that would drop every source
    # that only answers by rsID.
    with_rsid = [a for a in alleles if a.rsid]
    primary = with_rsid[0] if with_rsid else alleles[0]

    # `or nq.rsid`: an rsID-shaped query already knows its own identifier, and
    # a recoder block that carries coordinates but no rsID must not erase it.
    nq.rsid = primary.rsid or nq.rsid
    nq.chrom = primary.chrom or nq.chrom
    nq.pos = primary.pos or nq.pos
    nq.ref = primary.ref or nq.ref
    nq.alt = primary.alt or nq.alt
    nq.hgvsg = primary.hgvsg
    nq.hgvsc = primary.hgvsc
    nq.hgvsp = primary.hgvsp
    nq.spdi = primary.spdi
    nq.vcf_string = primary.vcf_string[0] if primary.vcf_string else None
    nq.other_ids = primary.other_ids
    nq.alternate_alleles = [a.as_dict() for a in alleles]

    if nq.pos:
        nq.start = nq.end = nq.pos

    if len(alleles) > 1:
        nq.status = "ambiguous"
        # Deliberately does not claim which allele the figures describe: at
        # this point no source has answered, and the pick is revisited once
        # they have (see prefer_allele). A note asserting it here would be
        # contradicted two lines further down the same report.
        nq.notes.append(
            f"'{nq.raw}' recodes to {len(alleles)} alternate alleles "
            f"({', '.join(a.allele for a in alleles)}). Query a specific "
            f"allele as chrom-pos-ref-alt to pin one explicitly."
        )

    # The gene symbol is what the literature is written in, and the coding HGVS
    # carries it: ENST... does not, but a RefSeq-anchored c. string often pairs
    # with one. Where it does not, the caller's VEP lookup fills it in.
    if primary.hgvsp:
        protein = primary.hgvsp[0].split(":")[-1]
        if protein:
            nq.literature_terms.append(protein)


def _resolve_gene(nq: NormalizedQuery, term: str) -> bool:
    """Attach a canonical gene record. Returns True when one was found."""
    result = mygene.query_gene(term)
    if result.status == "unavailable":
        nq.notes.append(
            f"MyGene.info could not be reached, so '{term}' was used as typed. "
            f"An out-of-date or alias symbol may therefore under-retrieve."
        )
        return False
    if result.status != "ok":
        return False

    gene = result.data["gene"]
    nq.gene_record = gene
    nq.gene_symbol = gene["symbol"]
    nq.gene_aliases = gene["aliases"]

    if gene["symbol"].upper() != term.upper():
        nq.notes.append(
            f"'{term}' resolved to the current HGNC symbol {gene['symbol']} "
            f"(matched on {result.data['matched_on']})."
        )
    if result.data.get("alternatives"):
        others = ", ".join(a["symbol"] for a in result.data["alternatives"]
                           if a["symbol"])
        if others:
            nq.notes.append(f"Other genes also matched and were not used: {others}.")

    pos = gene.get("position") or {}
    if pos.get("chrom") and pos.get("start") and pos.get("end"):
        nq.chrom = _clean_chrom(str(pos["chrom"]))
        nq.start, nq.end = int(pos["start"]), int(pos["end"])

    # Aliases are the point of this lookup for the literature step: a 2004
    # paper indexes the symbol that was current in 2004.
    nq.literature_terms.extend([gene["symbol"], *gene["aliases"][:8]])
    return True


def normalize(raw: str) -> NormalizedQuery:
    """Resolve any user string into the canonical form the pipeline searches."""
    raw = (raw or "").strip()
    shape = classify(raw)
    nq = NormalizedQuery(raw=raw, kind="gene", canonical=raw)

    # --- region: purely syntactic, no lookup needed ---------------------------
    if shape == "region":
        m = _REGION.match(raw)
        assert m is not None
        chrom, start, end = _clean_chrom(m.group(1)), _int(m.group(2)), _int(m.group(3))
        if start > end:
            start, end = end, start
            nq.notes.append("Start and end were reversed and have been swapped.")
        nq.kind, nq.chrom, nq.start, nq.end = "region", chrom, start, end
        nq.canonical = f"chr{chrom}:{start}-{end}"
        if nq.canonical != raw:
            nq.notes.append(f"Region normalised to {nq.canonical} (GRCh38).")
        return nq

    # --- anything variant-shaped: recode it -----------------------------------
    if shape in ("rsid", "vcf", "spdi", "hgvs", "bare_dbsnp"):
        term = raw
        if shape == "rsid":
            # 'RS 1799853' and 'rs1799853' are the same query.
            term = f"rs{_RSID.match(raw).group(1)}"  # type: ignore[union-attr]
            if term != raw:
                nq.notes.append(f"Input normalised to {term}.")
        elif shape == "bare_dbsnp":
            term = f"rs{raw}"
            nq.notes.append(
                f"'{raw}' read as the dbSNP identifier {term}. Prefix it with "
                f"'rs' to be unambiguous."
            )
        elif shape == "vcf":
            m = _VCF_LIKE.match(raw)
            assert m is not None
            term = (f"{_clean_chrom(m.group(1))}-{_int(m.group(2))}"
                    f"-{m.group(3).upper()}-{m.group(4).upper()}")
            if term != raw:
                nq.notes.append(f"Input normalised to the VCF string {term}.")

        nq.kind = "rsid" if shape in ("rsid", "bare_dbsnp") else "variant"
        nq.canonical = term
        if nq.kind == "rsid":
            # The user typed an rsID, so the rsID is already known. Recording it
            # before the recoder is asked is what makes a recoder outage cost
            # only the coordinates: Ensembl and IndiGen both take an rsID
            # directly, and without this they were skipped as "not applicable"
            # and the whole query came back empty because a *helper* was rate
            # limited. The recoder still overwrites this with dbSNP's own
            # spelling when it answers.
            nq.rsid = term

        # The recoder parses a VCF record, not a hyphenated variant id: it
        # answers "no variant found with ID '10-94942290-C-T'" for the latter,
        # which reads as absence and is nothing of the sort. The hyphenated
        # form is kept as the canonical id because that is what gnomAD wants.
        recoder_term = _vcf_record(term) if shape == "vcf" else term
        alleles, error, warnings = recoder.recode(recoder_term)
        nq.notes.extend(warnings)
        if alleles:
            _apply_recoded(nq, alleles)
            if nq.rsid:
                nq.canonical = nq.rsid
                nq.kind = "rsid"
                if nq.rsid != term:
                    nq.notes.append(f"{term} is {nq.rsid} in dbSNP.")
            elif nq.vcf_string:
                nq.canonical = nq.vcf_string
                nq.notes.append(
                    "No rsID exists for this variant; sources that only answer "
                    "by rsID will report it as not applicable, not as absent."
                )
        else:
            # Unresolved only when nothing usable came out of it. An rsID the
            # user typed is usable on its own, and calling that "unresolved"
            # would paint a complete, source-backed result as a failed query.
            nq.status = "ok" if nq.rsid else "unresolved"
            nq.notes.append(
                f"{error}. "
                + ("The identifier itself is still usable, so the sources that "
                   "take an rsID were queried with it; only the coordinates and "
                   "allele pair are missing. "
                   if nq.rsid else
                   "The query was passed through unchanged, so a source that "
                   "cannot parse it will report 'unavailable' rather than "
                   "'absent'. ")
                + "This is a normalisation failure, not evidence "
                "that the variant is unknown."
            )
            # An HGVS string still names its gene; keep that much for the
            # literature search even when the coordinate lookup failed.
            if shape == "hgvs" and ":" in raw:
                prefix = raw.split(":", 1)[0]
                if _GENE.match(prefix) and not prefix.upper().startswith(
                        ("NM_", "NR_", "NC_", "NP_", "ENST", "ENSP", "ENSG", "LRG_")):
                    _resolve_gene(nq, prefix)
        return nq

    # --- gene, or an unrecognised string ---------------------------------------
    if _resolve_gene(nq, raw):
        nq.kind = "gene"
        nq.canonical = nq.gene_symbol or raw
        return nq

    # Not a known gene. Before calling it unknown, try it as a variant: HGNC has
    # no monopoly on strings, and a legacy notation the shape rules missed is
    # better answered by the recoder than by a gene lookup that already failed.
    alleles, error, warnings = recoder.recode(raw)
    nq.notes.extend(warnings)
    if alleles:
        nq.kind = "variant"
        _apply_recoded(nq, alleles)
        nq.canonical = nq.rsid or nq.vcf_string or raw
        nq.notes.append(
            f"'{raw}' is not a known human gene symbol; it was resolved as a "
            f"variant instead."
        )
        if nq.rsid:
            nq.kind = "rsid"
        return nq

    nq.status = "unresolved"
    nq.kind = "gene"
    nq.canonical = raw.upper()
    nq.literature_terms = [raw]
    nq.notes.append(
        f"'{raw}' matched no human gene in MyGene.info and could not be parsed "
        f"as a variant by Ensembl ({error}). It was searched as typed."
    )
    return nq
