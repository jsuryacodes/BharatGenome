# Architecture

BharatGenome is one Next.js frontend and one FastAPI backend, deployed together
as a single Vercel project.

```
browser ──► Next.js (src/)  ──fetch /api/*──►  FastAPI (backend/app/)
                                                   │
                                   ┌───────────────┼────────────────┐
                                   ▼               ▼                ▼
                        IndianPopulation   GlobalReference   LiteratureProvider
                           Provider           Provider        (PubMedProvider)
                                   └──────► ComparisonEngine ◄──────┘
```

On Vercel, `vercel.json` rewrites `/api/*` to `api/index.py`, which puts the
FastAPI app on the same origin as the frontend. Locally the two run on
different ports and `NEXT_PUBLIC_API_BASE_URL` bridges them.

## The contract

`backend/app/schemas.py` and `src/lib/types.ts` are the same contract expressed
twice. **Change both in the same commit.** Everything else in the system is
downstream of these types, which is what lets five people work in parallel.

The key design decision is that every result carries its own status:

- `ProviderStatus` on identity, on each population's evidence, on the
  comparison, and on the literature result.
- `Provenance.sources[].configured` for every provider consulted.
- `Limitation[]` for what the result cannot tell you.

Nothing in the system returns a bare number. A number always arrives with the
provider that produced it and the reason to trust or distrust it.

## Layers

### `backend/app/providers/`

`GenomicProvider` is an ABC with two jobs: `resolve_identity()` and
`fetch_frequencies()`. Three scoped subclasses pin the population scope so an
implementation cannot mislabel itself:

```
GenomicProvider
├── IndianPopulationProvider   population_scope="indian"
├── GlobalReferenceProvider    population_scope="global"
└── FuturePopulationProvider   population_scope="other"
```

`population.py` ships two concrete providers backed by `http_adapter.py`. They
are unconfigured by default and become live the moment their endpoint env var
points at a service implementing the contract in
[data-providers.md](data-providers.md) — no code change required.

`registry.py` is the single wiring point. A provider added there appears in
`/api/health`, in every analysis, and in the provenance block automatically.

`query.py` classifies a raw search string as gene / variant / rsID.

### `backend/app/comparison/engine.py`

Pure functions over what providers returned. No I/O, no provider knowledge.

- `compare_allele_frequencies()` — per-allele difference, fold change, direction
- `_coverage()` — which sides had data and why a side is missing
- `_assess()` — confidence and its rationale
- `_summarise()` — the plain-language sentence a non-expert reads
- `build_evidence()` — observations, caveats, and research directions

Two invariants worth preserving:

1. If either side is missing, `allele_frequency_deltas` is empty. A one-sided
   frequency list is not a comparison, and the UI must never render it as one.
2. Differences are rounded to 6 decimal places before comparison, so float
   noise cannot decide which allele the summary talks about.

### `backend/app/literature/`

`LiteratureProvider` → `PubMedProvider`. `search()` is the only method a
teammate needs to complete; everything upstream already consumes
`LiteratureResult`.

### `backend/app/services/analysis.py`

Orchestration only: resolve identity → fan out to providers in parallel →
compare → interpret → attach literature, provenance, and limitations. The route
handlers in `main.py` contain no logic, so adding a provider never means editing
the API layer.

### `src/features/`

One directory per feature boundary, each owned by one teammate:

```
features/
├── explore/                 result composition, status badges
├── genomic-search/          search input and examples
├── population-comparison/   allele frequency bars, comparison panel, deltas
├── literature/              literature cards
├── learn-genomics/          concepts, concept cards, the conceptual flow
└── methodology/             live provider status
```

Shared primitives live in `src/components/ui.tsx`. Feature directories may
import from `components/` and `lib/`, but not from each other — the one
exception is the shared `StatusBadge`, which several features render.

## Visualisation

`AlleleFrequencyBar` renders only frequencies a provider actually returned.
Alleles with a `null` frequency are listed but never given a width, so the chart
cannot imply a value nobody measured. `ComparisonPanel` renders the delta table
only when a comparison exists. New chart types should follow the same rule:
render provider data, or render an explicit empty state.

## Testing

`backend/tests/` covers the two things that must not regress:

- `test_api.py` — with nothing configured, the API reports absence and invents
  nothing.
- `test_comparison.py` — the engine's arithmetic, direction, tie-breaking, and
  confidence thresholds.
- `test_provider_wiring.py` — with endpoints configured (stubbed at the HTTP
  boundary), the whole pipeline produces a real comparison.

The stub data in `test_provider_wiring.py` exists only inside that test. No
fabricated genomic value is ever shipped in the application.
