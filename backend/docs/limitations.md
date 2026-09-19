# Limitations

An honest account of what this prototype cannot do, and where its answers
should not be trusted. Written to be read before the tool is used, not after.

---

## 1. Limits that come from the data itself

**IndiGen is 1,029 genomes.** Absence of a variant from a 1,029-genome cohort is
weak evidence of absence from India. A variant at 0.1% frequency has a
substantial chance of appearing zero times by sampling alone. The tool reports
the allele number alongside every frequency and penalises small cohorts, but it
cannot manufacture statistical power that the cohort does not have.

**GenomeIndia's public API returns main-cohort frequency only.** The
sub-population breakdown — the bio-geographic and linguistic strata that are the
scientifically interesting part of a 83-population cohort — is available through
the web interface but not the API. So the prototype can say "this variant is at
3.1% in India" but cannot say "and at 9% in one Dravidian-speaking group". For a
country with India's population structure, that is a real ceiling on the
analysis, not a cosmetic one.

**"European ancestry" and "Indian" are both coarse.** `NFE` and `EUR` pool
populations that differ among themselves; "India-sampled" pools 83 populations
that differ enormously. A single fold change between two such aggregates is a
screening signal, not a finding.

**The 1000 Genomes SAS cohorts are diaspora cohorts.** GIH (Houston), PJL
(Lahore), BEB (Bangladesh), STU and ITU (UK) — none sampled in India. The tool
never treats them as Indian data, and quantifies how far off they are, but a
user reading `SAS` elsewhere in the literature should carry this caveat.

---

## 2. Limits of the assessment

**The score is a heuristic, not a calibrated statistic.** The weights in
`transferability.py` are reasoned, documented, and deliberately conservative,
but they are not fitted to an outcome dataset and carry no confidence interval.
A score of 45 means "several signals fired"; it does not mean "55% chance of
mis-transfer". Treat the label and the evidence lines as the output; treat the
number as a sort key.

**No confidence intervals on frequencies.** Allele frequencies are compared as
point estimates. Two frequencies that differ threefold may not differ
significantly when the cohorts are small. Adding Wilson intervals and testing the
difference is the most valuable single improvement available to this prototype.

**No linkage disequilibrium, and therefore no real imputation modelling.**
Imputation confidence depends on LD structure around a variant, which differs
between populations. This tool uses reference-panel MAF as a proxy for
imputability. That proxy is directionally right — variants rare in a panel impute
poorly — but it is not an imputation accuracy estimate, and it should not be
quoted as one.

**Polygenic scores are not evaluated.** PS-H03 mentions polygenic scores, and
this prototype assesses their *inputs*: whether the variants a score depends on
are represented and concordant in Indian data. It does not ingest a PRS weight
file, recompute a score, or estimate its performance in an Indian cohort. That
is the natural next step, and it is not implemented.

**Allele direction can still be ambiguous.** Folding to MAF removes most of the
ALT-versus-minor-allele confusion, but not at frequencies near 0.5, where the
tool sets `allele_direction_ambiguous` and asks the user to verify by hand
rather than guessing.

**Gene-scan European frequencies are annotations, not live values.** They are
gnomAD/1000G figures carried inside IndiGen records, which may lag the current
release. This is the trade that makes a whole-gene scan cost one request. Any
variant that matters should be re-queried by rsID for the live cross-reference.

---

## 3. Operational limits

**GenomeIndia GI-DB was down during this prototype's development.** Its API
returned a MongoDB connection error for every query. The client is written
against the documented API and its parsing is unit-tested against a recorded
successful response, but the GI-DB path has not been exercised end-to-end
against a live, healthy server. When GI-DB recovers, the assessment should be
re-run: it will gain a 9,768-genome cohort alongside IndiGen's 1,029, and some
labels will change.

**Rate limits bound throughput.** GI-DB allows 30 requests/minute, and PubMed 3
requests/second without an API key. This is a single-researcher tool, not a
batch annotation pipeline. Large analyses should use the bulk downloads from
each resource directly.

**The cache can serve stale data.** Responses are cached for 14 days so a demo
survives bad wifi. Set `TS_USE_CACHE=0`, or `POST /api/cache/clear`, when
currency matters.

**Upstream APIs are undocumented in places.** The IndiGen `data.php` endpoint is
the browser's own backend, not a published API; it may change without notice.
The code degrades to `unavailable` if it does, but it will not self-repair.

---

## 4. Scope boundaries, deliberately

This is a **research and literature-support aid**. It is not a clinical
genetic-testing or diagnostic product.

- It processes only already-open, de-identified, aggregate public resources.
- It accepts no individual-level genetic data, and has no endpoint that could.
- It produces no disease-risk prediction for any person, and its frequency
  comparisons are not clinical interpretation.
- Its outputs are statements about populations and reference panels.

A frequency difference between populations is not a statement about any
individual's risk, and should not be presented as one.
