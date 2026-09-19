# Methodology

How this prototype decides whether a variant or gene region is likely to be
well represented, or poorly transferable, for Indian populations.

PS-H03 | "Built on Someone Else's Genome" | KALACHAKRA 2K26

---

## 1. The question being answered

A polygenic risk score, an imputation panel, or a pharmacogenomic guideline is
built on a reference population. When that reference is European-ancestry data —
the current global default — two distinct things can go wrong for an Indian
cohort:

1. **Representation failure.** The variant is not in the reference at all. No
   weight exists for it, and an imputation panel cannot impute it. The tool is
   not wrong about the variant; it is silent about it.
2. **Transferability failure.** The variant *is* in the reference, but at a
   very different frequency. The weight exists and is applied, and it is
   miscalibrated. This is the more dangerous case, because nothing looks broken.

These are separate failures and the prototype reports them separately.

---

## 2. Sources, and what each one can honestly be used for

| Resource | Cohort | Sampled in India? | Used for |
|---|---|---|---|
| **IndiGen (CSIR-IGIB)** | 1,029 healthy Indian genomes | Yes | India-sampled allele frequency |
| **CSIR IndiGen mobile elements** | 1,029 genomes, Alu insertions only | Yes | India-sampled structural variation |
| **1000 Genomes (Ensembl)** | 2,504 genomes | **No** | Global + European reference; SAS as a *proxy* |
| **gnomAD v4** | ~807k individuals | **No** | Secondary global cross-reference; SAS as a *proxy* |
| **PubMed / PMC** | — | — | Literature retrieval |

**The proxy point matters and is easy to miss.** Every 1000 Genomes "South
Asian" cohort is a diaspora cohort: GIH is Gujarati Indians *in Houston*, PJL is
Punjabi *in Lahore*, BEB is Bengali *in Bangladesh*, STU and ITU are Sri Lankan
Tamil and Indian Telugu *in the UK*. Not one was sampled inside India. gnomAD's
`sas` carries the same caveat. So the tool never counts `SAS` as Indian data.
It is kept, labelled `india_proxy`, and used for a distinct purpose: measuring
how badly the proxy performs (§5).

All sources are GRCh38/hg38. No liftover is applied, and none is needed.

---

## 3. The four-state contract

Every source returns exactly one of:

| State | Meaning | Is it evidence? |
|---|---|---|
| `ok` | queried successfully, data found | **Yes** |
| `absent` | queried successfully, genuinely not in this resource | **Yes** |
| `unavailable` | the query could not be answered | **No** |
| `n/a` | this resource has no endpoint for this query type | **No** |

Collapsing `unavailable` into `absent` is the single most consequential bug
available in this problem space, because it converts an outage into a claim
about Indian populations. Three concrete cases the code defends against, all
observed against the live services:

- **A PHP-backed source can return HTTP 200, `Content-Type: application/json`,
  and a fatal error** when its database is down. Parsing by content type, or
  treating "the request did not throw" as success, yields an empty result set
  that reads as "not present in Indian genomes". `json_body` inspects the body,
  not the header, and IndiGen sits behind a circuit breaker so a session-long
  outage is reported quickly and identically every time.
- **Ensembl's batch variation endpoint omits an rsID it does not know**, rather
  than returning a null row. A missing key is unknown, never a frequency of
  zero. A zero is written only when a population's own allele rows already
  account for the whole cohort, which makes "not observed here" a measurement.
- **gnomAD sheds load** by answering HTTP 200 with `{"errors": [{"message":
  "Service overloaded"}]}`. It is retried with backoff, never recorded as
  absence.

A representation claim is made only when at least one India-sampled resource
returned `ok` or `absent`. Otherwise the verdict is `INSUFFICIENT_DATA`, and it
says so rather than producing a number.

---

## 4. Getting the India-sampled frequency right

IndiGen records carry 173 annotation fields, including `gnomAD_exome_SAS`,
`thousandg2015aug_sas` and `ExAC_SAS`. **None of these is the IndiGen cohort's
frequency.** They are global-database values attached by ANNOVAR. The cohort's
own frequency lives in the raw VCF `Info` string:

```
AC=63;AF=0.031;AN=2050;DP=25988;...
```

Reading `gnomAD_exome_SAS` (0.0468 for rs1799853) and calling it the Indian
frequency would substitute a diaspora number for the India-sampled number the
tool exists to surface — and it would look entirely plausible, because the two
are the same order of magnitude. The parser reads `Info`, and `AN` doubles as
the cohort-size check (2,050 alleles ≈ 1,025 genomes, as expected).

### The global side of a gene

No resource publishes a gene-level allele frequency, which is why a gene query
used to report `n/a` for every global source and leave the comparison reading
"not comparable". It is answered in two Ensembl calls instead:

```
GET /overlap/id/{ENSEMBL_GENE_ID}?feature=variation   which variants exist here
POST /variation/homo_sapiens?pops=1  {"ids": [...]}   how common they are
```

The first establishes coverage — the global catalogue holds *n* variants inside
this gene — and costs one request. The second fetches real 1000 Genomes
frequencies for the shortlist the IndiGen scan ranked highest, up to 200 rsIDs
per request, so the rows a reader actually sees carry live cohort data rather
than only the ANNOVAR annotation. Only rsIDs the overlap call placed inside the
gene are requested, so the two always describe the same locus.

---

## 5. The assessment

All frequencies are folded to **MAF** — `min(af, 1 - af)` — before comparison.
This is necessary because sources disagree about which allele they report:
Ensembl emits a row per allele, gnomAD reports ALT, and IndiGen's ANNOVAR
columns mix ALT and minor allele frequencies. Comparing an ALT frequency of
0.95 against a MAF
of 0.05 would manufacture a 19-fold "population divergence" out of a bookkeeping
difference. Where any frequency lies near 0.5, folding cannot disambiguate, so
`allele_direction_ambiguous` is set and the user is told to check by hand.

Frequencies are pooled across sources weighted by allele number, so a
deeply-sequenced cohort outweighs a shallow one.

Five signals, each subtracting from a score that starts at 100:

| Signal | Condition | Penalty |
|---|---|---|
| `strong_frequency_divergence` | \|log2(India/Europe)\| ≥ 1.5 (≈ 2.8× or more) | −40 |
| `moderate_frequency_divergence` | \|log2(India/Europe)\| ≥ 0.5 | −18 |
| `india_enriched` | India MAF ≥ 0.01 while European MAF < 0.001 | −35 |
| `diaspora_proxy_unreliable` | proxy differs from India-sampled by ≥ 50% | −15 |
| `rare_in_global_panels` | global MAF < 0.01 (imputes poorly) | −15 |
| `small_indian_cohort` | India-sampled AN < 400 | −10 |

**The diaspora-proxy error is the measurement most specific to this problem.**
It asks directly: *if you had used the SAS proxy instead of real Indian data,
how wrong would you have been?* For rs1799853 the answer is 56% — the proxy
overstates the Indian frequency by more than half.

Final labels: `WELL_REPRESENTED`, `MODERATE_DIVERGENCE`, `POORLY_TRANSFERABLE`,
`INDIA_ENRICHED`, `ABSENT_FROM_INDIAN_PANELS`, `INSUFFICIENT_DATA`, `GENE_SCAN`.

---

## 6. Gene and region queries are scanned, not scored

A gene has no single allele frequency. Averaging the MAFs of the 3,950 variants
in the CYP2C9 region produces a number that describes nothing, and attaching a
transferability score to it would be a fabricated finding. So gene and region
queries return `GENE_SCAN` with no pooled score, and are answered per variant:
each is compared against its own European-ancestry annotation, then ranked by
divergence, with protein-altering and India-enriched variants called out.

How the scan ranks and reports:

- **Same allele, no folding.** The European figure is the annotation inside that
  very IndiGen record, so both frequencies describe the same ALT allele and are
  compared directly. Folding to MAF would erase a gap wherever the allele is the
  major one in one population and the minor one in the other.
- **Ranked by absolute difference.** A ratio ranks rare noise first (0.6% vs
  0.02% is "30×"); the absolute gap ranks CYP2C19\*2 (37% vs 15%) above it.
- **Inside the gene only.** An IndiGen gene query also returns the intergenic
  flank (half of CYP2C19's records sit between CYP2C19 and CYP2C9). Those are
  counted, not ranked.
- **One row per haplotype.** Common variants whose India *and* Europe
  frequencies both agree within two points are reported once, with the others
  listed as "likely one haplotype". Rare variants are never merged.
- **The lead variant** is the widest notable gap among variants with a
  non-benign ClinVar statement, a protein change, or an exonic/splice/UTR
  position; failing that, the widest gap overall. It must be an SNV with an
  rsID, and it is then cross-referenced live against 1000 Genomes and gnomAD.
- **A disagreement check.** Where the India-sampled frequency sits ten points
  and threefold away from the South Asian diaspora annotation, the row is shown
  with that stated and is never made the lead: a calling artefact is likelier
  than biology.
- IndiGen frequencies are read from the exact AC/AN counts, not the INFO `AF`,
  which is rounded to three decimals.

Where a European frequency is zero, no fold change is reported at all. A ratio
against zero — or against the floor that stands in for it — prints as something
like "1780×", which reads as a measurement and is not one. The honest statement
is `"not observed in European-ancestry data"`.

Gene-scan European frequencies come from annotations inside the IndiGen records
rather than live fetches, which is what makes a whole-gene comparison cost one
request. Any variant of interest should be re-queried by rsID, which runs the
full live cross-reference.

---

## 7. Literature retrieval

Searching an rsID alone mostly fails: a paper about rs1799853 says "CYP2C9*2".
So each query is expanded over {rsID, gene symbol, star-allele form} via VEP,
and run in three tiers — India-specific, transferability-specific, then broad.
Results are scored on India relevance, transferability relevance, and open-access
availability, and the tier that produced each paper is reported.

---

## 8. Ethics and data governance

The consent and data-governance frameworks behind India's public genomic
resources are why aggregate summary statistics are public while
individual-level genomes are not, and this
prototype is built to stay on the public side of that line by construction: it
reads only aggregate, de-identified, already-open resources over public APIs,
stores no individual-level genotypes, and has no endpoint that accepts one.

The output is a statement about *populations and reference panels*, never about
a person. It produces no individual disease-risk prediction, and the frequency
comparisons here do not constitute clinical interpretation. It is a research and
literature-support aid for researchers and students, not a diagnostic product.

See `limitations.md` for what this means in practice.
