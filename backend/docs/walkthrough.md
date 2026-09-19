# Testing the backend: a walkthrough

Written for: someone setting this up on a fresh machine and wanting to confirm
each piece actually works, in the order the pipeline runs.

Every step below prints something you can check. Where a step needs a key that
may not be set, it says so and says what happens without it.

---

## 0. Setup

```bash
cd backend

python -m venv .venv
.venv/Scripts/activate          # Windows;  source .venv/bin/activate on macOS/Linux
pip install -r requirements.txt

cp .env.example .env
```

Then open `.env` and fill in what you have. Nothing is mandatory — the service
runs with an empty `.env` — but two entries change what you will see:

| Variable | What it does | Without it |
|---|---|---|
| `TS_NCBI_API_KEY` | Lifts PubMed from 3 to 10 requests/sec | Literature search still works, slower |
| an LLM key | Writes the report's prose sections | Reports generate with every number, each prose section replaced by the reason it is missing |

Pick one LLM provider with `TS_LLM_PROVIDER`:

| Provider | Key | Notes |
|---|---|---|
| `anthropic` | `ANTHROPIC_API_KEY` | Default |
| `gemini` | `GEMINI_API_KEY` | From <https://aistudio.google.com/apikey> |
| `txgemma` | `HF_TOKEN` | Self-hosting only — see the section at the end |

Your NCBI and Gemini keys are already in `.env`, with `TS_LLM_PROVIDER=gemini`.
That file is gitignored and is never committed.

Start the server:

```bash
python -m uvicorn app.main:app --reload --port 8000
```

Interactive API docs: <http://127.0.0.1:8000/docs>

---

## 1. Are the upstream databases reachable?

```bash
curl -s "http://127.0.0.1:8000/api/health" | python -m json.tool
```

Eight probes. Expect `1000genomes`, `gnomad`, `indigen`, `csir_alu`, `recoder`,
`mygene` and `pubmed` up.

**`genomeindia` is very likely down.** GI-DB's own MongoDB has been refusing
connections; the API answers HTTP 200 with a PHP fatal error in the body. The
service detects that and reports `unavailable`, which is *not* evidence that a
variant is absent from India. That distinction is the point of the whole
four-state contract, and it is worth seeing it work rather than hearing about it.

The first call takes ~35 s because the CSIR VCF index is built on first use.
Every call after that is instant — the index is cached to `cache/`.

---

## 2. Query normalisation

This is the new front door. Every notation below resolves to the same variant:

```bash
curl -s "http://127.0.0.1:8000/api/normalize?q=rs1799853"
curl -s "http://127.0.0.1:8000/api/normalize?q=NC_000010.11:g.94942290C>T"
curl -s "http://127.0.0.1:8000/api/normalize?q=10-94942290-C-T"
curl -s "http://127.0.0.1:8000/api/normalize?q=chr10:94942290:C:T"
curl -s "http://127.0.0.1:8000/api/normalize?q=CYP2C9:c.430C>T"
```

Each returns `"canonical": "rs1799853"` with GRCh38 coordinates, HGVS in three
flavours, and SPDI — resolved through the **Ensembl Variant Recoder**.

Gene aliases go through **MyGene.info**:

```bash
curl -s "http://127.0.0.1:8000/api/normalize?q=CYPIIC9"   # -> CYP2C9
curl -s "http://127.0.0.1:8000/api/normalize?q=mthfr"     # -> MTHFR
```

Read the `notes` array on any of these. Every rewrite is recorded there, so a
report can state which string was actually searched.

Worth trying deliberately: a string that is neither.

```bash
curl -s "http://127.0.0.1:8000/api/normalize?q=notagene123xyz"
```

`"status": "unresolved"` with a note saying it matched no gene and could not be
parsed as a variant. It is **not** silently turned into a gene query — that
would come back "not found" and read as a scientific finding.

---

## 3. The full cross-reference

```bash
curl -s "http://127.0.0.1:8000/api/lookup?q=rs1799853&max_papers=5" | python -m json.tool
```

Takes ~10 s cold. What to look for:

- `sources` — five entries, each with one of `ok` / `absent` / `unavailable` / `n/a`
- `coverage.verdict` — `COMPARABLE`
- `assessment.label` — `POORLY_TRANSFERABLE`, score 45
- `assessment.frequencies_compared` — India-sampled MAF **0.031** vs
  European-ancestry **0.131**. That is CYP2C9\*2, a 4.2× divergence, and it is a
  real result: a warfarin dosing algorithm calibrated on European frequencies
  is calibrated on a variant four times commoner there than in the IndiGen cohort.
- `sources.csir_alu.status` — `n/a`, because an Alu-insertion callset cannot
  hold an SNV. Note it is *not* `absent`.

Faster variants of the same call:

```bash
curl -s "http://127.0.0.1:8000/api/lookup?q=rs1799853&literature=false"
curl -s "http://127.0.0.1:8000/api/frequencies?q=rs9923231"      # VKORC1
```

---

## 4. The CSIR mobile-element callset

`backend/CSIR data.vcf` is 21,981 Alu insertions genotyped across 1,021 IndiGen
samples. It carries no `AF` in INFO, so frequencies are computed from the
genotype columns directly — genuine India-sampled frequencies for variants the
global SNV panels do not carry at all.

```bash
curl -s "http://127.0.0.1:8000/api/cohorts" | python -m json.tool
```

Look at `csir_callset`: 21,981 insertions, 1,021 samples, **5,889 common in
India** (AF ≥ 1 %).

A gene that actually contains one:

```bash
curl -s "http://127.0.0.1:8000/api/lookup?q=HEXA&literature=false" | python -m json.tool
```

`sources.csir_alu` returns `ALU_IndiGen_ALU_18136` at chr15:72347210, **AF 0.916,
AN 2,026** — an insertion carried by ~92 % of Indian chromosomes, inside HEXA.

Compare with a gene that contains none:

```bash
curl -s "http://127.0.0.1:8000/api/lookup?q=CYP2C9&literature=false"
```

`csir_alu` is `absent` — and the reason string scopes that absence to mobile
elements, because that is the only thing this file can speak to.

---

## 5. Literature retrieval

```bash
curl -s "http://127.0.0.1:8000/api/literature?q=rs1799853&max_papers=6" | python -m json.tool
```

Three tiers run in order — India-specific, transferability, broad — over the
*normalised* term set, so the search includes `CYP2C9` and `p.Arg144Cys`, not
just the rsID. Papers about this variant are written under those names.

Check `n_fulltext_retrieved`: for open-access papers the PMC full text is pulled
and the Methods sections are kept. That is what lets the summariser say which
cohort a finding was measured in, rather than guessing from the title.

`tier` on each paper tells you which search found it. `india_relevant` is set
from the title, abstract and MeSH terms.

---

## 6. Report generation

Without an LLM key — every measured result, no prose:

```bash
curl -s "http://127.0.0.1:8000/api/report?q=rs1799853&format=markdown&narrative=false" -o report.md
```

Open `report.md`. Sections: assessment, executive summary, query and
normalisation, data sources queried, allele frequencies, cross-database
comparison, computed evidence, scoring signals, CSIR callset, literature survey
with numbered references, methods, limitations.

Each prose section that was not generated says **why**, in place of the text.
A silently missing section reads as "nothing to report", which is a different
claim from "not generated".

With an LLM key set in `.env`, drop the flag:

```bash
curl -s "http://127.0.0.1:8000/api/report?q=rs1799853&format=markdown" -o report.md
```

Takes ~26 s. The executive summary, comparison and literature survey are now
written, each labelled with the model that wrote it. **Every number in the report
still comes from the pipeline** — the model is handed the computed figures and is
instructed to introduce none of its own, cite only the PMIDs it was given, and
never describe an `unavailable` source as showing absence.

Worth spot-checking once, because it is the property the whole design rests on.
The generated summary cites an odds ratio for rs1799853:

```
OR = 0.31, 95% CI: 0.01–5.83; p = 0.439   (PMID: 40092865)
```

That is not in the abstract. Confirm it came from the retrieved full text rather
than from the model's memory:

```bash
python -c "
from app.sources import pubmed
ft = pubmed.fetch_fulltext('PMC11904140')
blob = ' '.join(s['text'] for s in ft['sections'])
i = blob.find('0.31')
print(blob[i-110:i+60])
"
```

It prints the source sentence — and note the model picked the correct variant's
row out of a table listing several. That is what the PMC full-text step buys.

JSON instead of Markdown, for a frontend to render:

```bash
curl -s "http://127.0.0.1:8000/api/report?q=CYP2C9&format=json" | python -m json.tool
```

Check whether the narrative will run before spending a request:

```bash
curl -s "http://127.0.0.1:8000/api/llm"
```

---

## 7. Test suite

```bash
python -m pytest
```

123 tests, no network. Worth knowing what they pin:

- `test_normalize.py` — a recoder outage never downgrades a variant query into a
  gene query; every rewrite is recorded; a multi-allelic rsID is pinned
  deterministically
- `test_csir.py` — AC/AN arithmetic, no-calls lowering AN rather than counting
  as reference, and an SNV query returning `n/a` rather than `absent`
- `test_http.py` — the 60-second total deadline holds across retries and 429
  backoff
- `test_llm.py` — every failure mode returns a stated reason; TxGemma's system
  prompt is folded into the user turn (Gemma has no system role)
- `test_report.py` — a report without an LLM still carries every number, and an
  `unavailable` source is never rendered as evidence

---

## Switching providers

```bash
# in .env — pick one
TS_LLM_PROVIDER=gemini      # GEMINI_API_KEY
TS_LLM_PROVIDER=anthropic   # ANTHROPIC_API_KEY
```

Check which one is live without spending a request:

```bash
curl -s "http://127.0.0.1:8000/api/llm"
```

### Gemini notes

The **pro** tiers are not on the free quota and return HTTP 429; the **flash**
models are. `gemini-3.8-flash` is the newest that answers, and is the default.

The 3.x models think before answering, and return that reasoning as `parts`
flagged `thought: true` in the same content block as the answer. The provider
filters them — otherwise the model's private reasoning would be pasted into the
middle of a research report. If a section comes back empty with
`finishReason=MAX_TOKENS`, the token budget went on thinking: **raise**
`TS_LLM_MAX_TOKENS`, do not lower it.

### TxGemma

Supported, but not currently runnable through Hugging Face, for two independent
reasons:

1. **No inference provider serves it.** `google/txgemma-9b-chat` reports
   `"inference": null` with an empty provider list, so `router.huggingface.co`
   cannot route it however the token is scoped. You can verify this yourself:

   ```bash
   curl -s https://huggingface.co/api/models/google/txgemma-9b-chat      | python -c "import json,sys; d=json.load(sys.stdin); print(d.get('inference'), d.get('inferenceProviderMapping'))"
   ```

2. **The weights are gated.** Request access at
   <https://huggingface.co/google/txgemma-9b-chat>. Until it is granted, both the
   router and the file downloads return 403 "not in the authorized list".

So running TxGemma means self-hosting. Once the gate is granted, serve it with
vLLM, TGI or Ollama and point the base URL at it:

```bash
TS_LLM_PROVIDER=txgemma
TS_TXGEMMA_BASE_URL=http://localhost:8000/v1
```

Use a `-chat` variant. The `-predict` checkpoints answer Therapeutics Data
Commons benchmark prompts and return a label, not prose; the provider refuses
them before spending a request.

And the substantive caveat, separate from the plumbing: TxGemma is fine-tuned on
drug-discovery tasks whose inputs are SMILES strings and protein sequences. This
pipeline produces allele-frequency tables and PubMed abstracts, so TxGemma would
be doing general scientific writing rather than the task it was tuned for, and at
9B it writes a weaker survey than either other provider.

---

## Timeouts

Two independent bounds, both configurable in `.env`:

- `TS_HTTP_TIMEOUT=60` — one attempt
- `TS_HTTP_DEADLINE=60` — the whole call, including retries and 429 backoff

The second one matters. NCBI stops answering entirely once it decides a client
has been impolite, and without a total deadline three retries each burning a
60-second timeout block a request for minutes. Past the deadline the call gives
up, and the source is reported `unavailable` — never `absent`.

You can watch it work:

```bash
python -c "
import time
from app.core.http import request
t = time.time()
r = request('GET', 'https://10.255.255.1/hang', tries=3)
print(r, round(time.time() - t, 1), 'seconds')
"
```

Prints `None 60.0 seconds`.
