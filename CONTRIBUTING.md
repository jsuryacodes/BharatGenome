# Contributing to BharatGenome

Five people can work on this at once. The layers are separated so you should
rarely need to touch someone else's directory.

## Ground rules

1. **Never fabricate genomic evidence.** No invented frequencies, papers,
   PMIDs, authors, or conclusions. If a source has nothing, return a status
   saying so. The one exception is the home page teaching example, which is
   visibly labelled *"Illustrative example — not real data"*.
2. **Never commit a genomic dataset.** No VCFs, no frequency dumps, no
   "small sample" extracts. Providers fetch live.
3. **Never commit secrets.** Add new variables to `.env.example` with an empty
   value. Server-side secrets must not use the `NEXT_PUBLIC_` prefix.
4. **Never store individual-level genetic data**, in Supabase or anywhere else.
5. **No clinical claims.** See the list at the end of
   [docs/methodology.md](docs/methodology.md).

## Local development

```bash
npm install
cp .env.example .env.local
npm run dev                                          # frontend :3000

python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements-dev.txt
npm run dev:api                                      # backend :8000
```

Set `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000` in `.env.local` so the
frontend talks to your local backend.

Before opening a PR:

```bash
npm run lint && npm run typecheck && npm run build
npm run test:api
cd backend && .venv/bin/ruff check . && .venv/bin/mypy
```

## Branching and PRs

- Branch from `main`: `feat/<area>-<short-description>`, `fix/…`, `docs/….`
- One area per PR. A PR that touches two feature directories usually wants to
  be two PRs.
- PR description says what changed, how you verified it, and — if you touched a
  provider or the comparison engine — what a reviewer should not trust yet.
- Checks must pass. Do not merge red.

## Where your feature belongs

| You are the… | You work in | Read first |
| --- | --- | --- |
| Genomic data teammate | `backend/app/providers/` | [docs/data-providers.md](docs/data-providers.md) |
| Literature teammate | `backend/app/literature/` | [docs/data-providers.md](docs/data-providers.md#literature-providers) |
| Frontend teammate | `src/features/population-comparison/`, `src/features/explore/` | [docs/architecture.md](docs/architecture.md) |
| Education teammate | `src/features/learn-genomics/` | this file, below |
| Integration teammate | `src/features/explore/`, `backend/app/services/` | [docs/architecture.md](docs/architecture.md) |

### The one shared file

`backend/app/schemas.py` and `src/lib/types.ts` are the same contract written
twice. **If you change one, change the other in the same commit**, and say so in
the PR title — it affects everyone.

## How to add a genomic provider

Full detail in [docs/data-providers.md](docs/data-providers.md). In brief:

1. Easiest path: implement the HTTP contract in your own service and set
   `INDIAN_PROVIDER_ENDPOINT` or `GLOBAL_PROVIDER_ENDPOINT`. No code change.
2. Otherwise subclass `IndianPopulationProvider` / `GlobalReferenceProvider` /
   `FuturePopulationProvider` in `backend/app/providers/`, implement the four
   abstract methods, and register the instance in `providers/registry.py`.
3. Seed a descriptive row in a new `supabase/migrations/` file — metadata only,
   never a credential.
4. Add a test modelled on `backend/tests/test_provider_wiring.py`: stub the
   network boundary and assert a real comparison comes out.

Checklist before you open the PR:

- [ ] Unconfigured state returns `not_configured` with a useful hint.
- [ ] An empty source returns `no_data`, not an empty success.
- [ ] A failing source returns `error` with the reason.
- [ ] No frequency is ever defaulted or copied from the other population.
- [ ] The source's licence and attribution terms are honoured, and only
      aggregate data is requested.

## How to add a literature provider

1. Create `backend/app/literature/<name>.py`.
2. Subclass `LiteratureProvider`; implement `is_configured()`,
   `configuration_hint()`, and `search()`.
3. Point `LITERATURE_PROVIDER` at it, or generalise to a registry list mirroring
   `providers/registry.py`.
4. Map each real record into `LiteratureItem`. Leave a field `null` rather than
   filling it in from inference.

## Adding a Learn Genomics concept

Append to a group in `src/features/learn-genomics/concepts.tsx`:

```tsx
{
  id: "kebab-case-anchor",
  term: "What is …?",
  simple: "Two or three sentences, no jargon that isn't defined nearby.",
  analogy: "an everyday comparison that survives scrutiny.",
  visual: <BaseStrip highlight={3} />,   // optional, keep it plain
  whyItMatters: "One sentence tying it back to the BharatGenome comparison.",
}
```

Every concept needs `whyItMatters` — that field is what keeps the section part
of the product rather than a detached glossary. Prefer clarity over animation;
a static card that lands beats a transition that distracts.
