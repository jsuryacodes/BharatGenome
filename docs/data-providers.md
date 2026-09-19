# Data providers

BharatGenome bundles **no genomic datasets**. A provider is the only component
permitted to produce a genomic number, and every provider is off until its
endpoint environment variable is set.

## The rule

> A provider returns what a real source gave it, or an explicit status saying
> why it returned nothing. It never estimates, defaults, or fabricates a value.

`ProviderStatus` is how that is expressed:

| Status | Meaning |
| --- | --- |
| `ok` | Real data was returned. |
| `not_configured` | The provider's endpoint env var is unset. |
| `no_data` | The source was reached and has no record for this query. |
| `unsupported_query` | This provider cannot answer this kind of query. |
| `error` | The source was reached and failed. The message says how. |

## Population providers

### Option A — implement the HTTP contract (no Python needed)

The shipped providers (`backend/app/providers/population.py`) are generic HTTP
adapters. Stand up a service that speaks the contract below, set the endpoint
env var, and BharatGenome uses it immediately.

```
GET {endpoint}/identity?query=<q>&kind=<gene|variant|rsid>
```

```jsonc
{
  "resolved_query": "rs1801133",
  "kind": "rsid",
  "gene_symbol": "MTHFR",
  "rsid": "rs1801133",
  "chromosome": "1",
  "position": 11796321,
  "reference_allele": "G",
  "alternate_alleles": ["A"],
  "assembly": "GRCh38",
  "status": "ok"
}
```

```
GET {endpoint}/frequencies?query=<q>&kind=<gene|variant|rsid>
```

```jsonc
{
  "population_label": "Indian population (aggregate)",
  "dataset_version": "cohort-2026-01",
  "sample_size": 8000,
  "frequencies": [
    { "allele": "G", "frequency": 0.61, "allele_count": null, "allele_number": null },
    { "allele": "A", "frequency": 0.39, "allele_count": null, "allele_number": null }
  ]
}
```

Notes:

- `frequency` is 0–1, not a percentage. Use `null` if the allele is known but
  its frequency is not — the UI will list it without drawing a bar.
- Unknown fields are ignored; missing fields fall back to provider metadata.
- An empty `frequencies` array becomes `no_data`, not an empty chart.
- If the endpoint needs auth, set the matching `*_API_KEY`; it is sent as
  `Authorization: Bearer <key>`.

Environment variables:

| Scope | Endpoint | API key |
| --- | --- | --- |
| Indian | `INDIAN_PROVIDER_ENDPOINT` | `INDIAN_PROVIDER_API_KEY` |
| Global | `GLOBAL_PROVIDER_ENDPOINT` | `GLOBAL_PROVIDER_API_KEY` |

### Option B — write a provider class

For a source that does not fit the HTTP contract (a client library, a different
API shape, a local index), subclass the scoped ABC directly.

1. Create `backend/app/providers/<name>.py`.
2. Subclass `IndianPopulationProvider`, `GlobalReferenceProvider`, or
   `FuturePopulationProvider` from `providers/base.py`.
3. Set the class attributes: `provider_id`, `label`, `population_label`, and
   optionally `dataset_version`, `url`, `supported_kinds`.
4. Implement `is_configured()`, `configuration_hint()`, `resolve_identity()`,
   and `fetch_frequencies()`.
5. Register the instance in `backend/app/providers/registry.py`.
6. Add a row to `supabase/migrations/` seeding `provider_registry` (descriptive
   metadata only — never a credential).
7. Add a test following `backend/tests/test_provider_wiring.py`: stub the
   network boundary, assert a real comparison comes out the other end.

Nothing else changes. `/api/health`, the analysis pipeline, the provenance
block, and the methodology page all pick the provider up from the registry.

### Intended real backends

| Scope | Intended sources |
| --- | --- |
| Indian | GenomeIndia / IndiGen-derived aggregate allele frequencies |
| Global | gnomAD or an equivalent broad reference aggregation |

These are integration *targets*, not shipped integrations. Whoever connects one
is responsible for honouring that source's licence, access terms, and
attribution requirements — and for serving aggregates only.

## Literature providers

`backend/app/literature/base.py` defines `LiteratureProvider`;
`pubmed.py` implements `PubMedProvider` against NCBI E-utilities.

To enable it, set `PUBMED_BASE_URL` to
`https://eutils.ncbi.nlm.nih.gov/entrez/eutils` and optionally `PUBMED_API_KEY`
for a higher rate limit.

To add another source:

1. Create `backend/app/literature/<name>.py`.
2. Subclass `LiteratureProvider` and implement `is_configured()`,
   `configuration_hint()`, and `search()`.
3. Point `LITERATURE_PROVIDER` at it (or generalise to a list, mirroring
   `providers/registry.py`).

The workflow it serves:

```
gene / variant → literature search → relevant papers
               → population context → evidence summary
```

**Never fabricate** a title, author, PMID, journal, year, URL, abstract, or
conclusion. If a source returns nothing, return `no_data` with a message.

## Caching

`supabase/migrations/` defines a `literature_cache` table (`cache_key`,
`payload`, `expires_at`) for whoever wants to avoid re-querying external
literature APIs. It is not wired up yet — the literature provider currently
queries live on every request.
