# Methodology

The user-facing version of this document is the
[`/methodology`](../src/app/methodology/page.tsx) page. This file is the
engineering companion to it.

## What is being compared

For one gene, variant, or rsID:

1. **Allele frequencies** observed in Indian population data.
2. **Allele frequencies** observed in broader global reference data.
3. **Data availability** on each side — which is itself a finding.

"Indian" means aggregate evidence from Indian population cohorts. "Global"
means broad multi-population reference aggregations. Neither is a gold standard
for the other. An aggregate Indian figure also averages over substantial
internal population structure, and every result says so.

## Population representation

Genomic reference resources reflect the populations that were sequenced.
India's share of that data is small relative to both its population and its
genetic diversity. BharatGenome treats that imbalance as a measurable property
of an individual result, reported next to the result, rather than as background
context stated once on a landing page.

The consequence chain the product is built around:

```
under-representation in reference data
  → allele frequencies that do not describe the population
  → filters, panels, imputation, GWAS and risk scores calibrated elsewhere
  → findings that transfer only partially
```

## How a result is produced

1. **Resolve the query.** `providers/query.py` classifies the string; each
   configured provider is asked to resolve it into coordinates and alleles. If
   none can, that is reported. No coordinate is guessed.
2. **Ask each population provider independently.** Indian-scope and global-scope
   providers run in parallel against the same resolved identity. Each returns
   its own frequencies, sample size, and dataset version — or a status
   explaining its silence.
3. **Compare only what both sides supplied.** If either side is missing, no
   comparison is produced at all.
4. **Assess confidence.** Derived from data availability and the smaller
   cohort's sample size, always shipped with its rationale, and `unknown`
   whenever the comparison could not run.
5. **Attach literature and provenance.** Every source consulted is listed with
   whether it was configured and whether it answered.

### Thresholds

Both live in `backend/app/comparison/engine.py` and are deliberately visible:

| Constant | Value | Meaning |
| --- | --- | --- |
| `SIMILARITY_THRESHOLD` | 0.05 | Below this absolute difference, the two populations are described as "similar" rather than divergent. |
| `NOTABLE_THRESHOLD` | 0.10 | At or above this, the difference is called out in the summary and triggers a research-direction item. |

These are presentation thresholds for making a comparison readable. They are
not statistical significance tests, and the product does not describe them as
such.

### Confidence

| Level | Condition |
| --- | --- |
| `unknown` | The comparison could not run — a side is missing. |
| `low` | A sample size was not reported, or the smaller cohort is under 500. |
| `moderate` | Both cohorts report at least 500 samples. |
| `high` | Both cohorts report at least 5,000 samples. |

Confidence describes how precisely the frequencies were estimated. It says
nothing about biological or clinical significance.

## How literature is incorporated

```
gene / variant → literature search with population context
               → relevant papers → evidence summary
```

Literature is retrieved from a configured provider and listed with its
identifiers and the population context used to find it. BharatGenome does not
generate citations, PMIDs, abstracts, or conclusions, and does not summarise
papers it has not retrieved.

## Where real data providers fit

See [data-providers.md](data-providers.md). The short version: providers are the
only components permitted to produce a genomic number, each is off until its
endpoint is configured, and an unconfigured system reports absence rather than
estimating.

## Limitations of this version

- **Research prototype.** No diagnosis, treatment advice, disease prediction, or
  clinical decision support. Not for clinical use.
- **No bundled genomic datasets**, and no synthetic stand-ins for one.
- **Absence is reported, not filled in.** No value is imputed, defaulted, or
  carried over from the other population.
- **Aggregates only.** No individual-level genetic data is collected, processed,
  or stored anywhere in the system.
- **"Indian" is one aggregate scope today.** Regional cohort providers would be
  registered as `FuturePopulationProvider` implementations.
- **Confidence uses availability and sample size only.** It does not model
  ancestry matching, coverage depth, or call quality.

## Claims the product does not make

The product must never state or imply that:

- a variant causes, predicts, or diagnoses a condition;
- a frequency difference has a clinical consequence for an individual;
- a population is genetically superior, inferior, or "more normal";
- the reference genome is what a genome ought to look like;
- absence of a comparison means the populations are alike.

If a new feature would require any of these, it does not ship.
