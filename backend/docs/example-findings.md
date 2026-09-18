# Worked examples

Regenerate with `python -m cli.examples`. Full JSON for each is in `results/`.

All frequencies are MAF. "India" is India-sampled data (IndiGen; GenomeIndia was
offline when these were produced). "Europe" is 1000 Genomes EUR / gnomAD NFE.
"Proxy error" is how far the diaspora South-Asian proxy sits from the
India-sampled value.

| Query | Gene | Label | India | Europe | Fold | Proxy error |
|---|---|---|---|---|---|---|
| rs1799853 | CYP2C9 | `POORLY_TRANSFERABLE` | 0.0310 | 0.1310 | 0.24× | **56%** |
| rs1057910 | CYP2C9 | `MODERATE_DIVERGENCE` | 0.1090 | 0.0648 | 1.68× | 1% |
| rs9923231 | VKORC1 | `MODERATE_DIVERGENCE` | 0.1890 | 0.3797 | 0.50× | 6% |
| rs4244285 | CYP2C19 | `MODERATE_DIVERGENCE` | 0.3680 | 0.1477 | 2.49× | 13% |
| CYP2C9 | — | `GENE_SCAN` | 3,950 variants scanned, 46 India-enriched | | | |
| MTHFR | — | `GENE_SCAN` | see `results/MTHFR.json` | | | |

---

## What these actually show

**The frequency divergences are real and they are large.** CYP2C19\*2
(rs4244285), the clopidogrel non-response allele, sits at 37% in Indian data
against 15% in European-ancestry data — two and a half times. VKORC1 -1639G>A
(rs9923231), the largest single genetic contributor to warfarin dose, runs the
other way: 19% against 38%. A dosing algorithm calibrated on European cohorts is
applying weights derived from a population where these alleles are at a
materially different frequency. This is the PS's premise, measured on four real
pharmacogenes.

**The diaspora proxy is not uniformly wrong, and that is the more useful
finding.** For three of these four variants the South-Asian proxy lands within
13% of the India-sampled value — close enough to be a serviceable stand-in. For
rs1799853 it overstates the Indian frequency by 56%.

That asymmetry is the practical point. If the proxy were reliably bad, everyone
would already have stopped using it. Because it is usually fine, it gets trusted
by default — and then fails silently on the specific variants where it matters,
with nothing in the output to signal that this was one of those variants. A
researcher cannot tell the 1% case from the 56% case without checking, and
checking is precisely what this tool automates.

**One case, four labels.** rs1057910 (CYP2C9\*3) is *more* common in India than
in Europe; rs1799853 (CYP2C9\*2) is much *less* common. Both sit in the same
gene, and a gene-level statement about CYP2C9 transferability would be wrong in
one direction or the other. This is why gene queries return a per-variant scan
rather than a pooled score.

---

## Caveats specific to this run

- **GenomeIndia GI-DB was offline** (its MongoDB backend was refusing
  connections) for every query in this table. The India-sampled column therefore
  rests on IndiGen's 1,029 genomes alone. When GI-DB recovers, these should be
  re-run against its 9,768 genomes; the numbers will move and some labels may
  change. The tool reported this as `unavailable` throughout and never counted
  it as evidence.
- **These are point estimates with no confidence intervals.** A 1,029-genome
  cohort gives roughly ±1% precision on a 3% frequency. The fold changes above
  are directionally sound; the second decimal place is not.
- **Nothing here is clinical guidance.** These are statements about reference
  panels and population frequencies, not about any person's drug response.
