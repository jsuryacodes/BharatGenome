-- BharatGenome application metadata.
--
-- SCOPE RULE: this database holds application metadata only. It must never
-- store individual-level genetic data. Population-level genomic evidence is
-- fetched live from providers and is not persisted here either, beyond the
-- short-lived literature cache below.

-- ---------------------------------------------------------------------------
-- Provider configuration metadata (which providers exist, not their secrets)
-- ---------------------------------------------------------------------------
create table if not exists public.provider_registry (
  provider_id   text primary key,
  label         text not null,
  kind          text not null check (
                  kind in ('indian_population', 'global_reference',
                           'literature', 'annotation')),
  population_scope text check (population_scope in ('indian', 'global', 'other')),
  homepage_url  text,
  -- Name of the env var that switches this provider on. The value of that var
  -- lives in the environment, never in this table.
  endpoint_env  text,
  notes         text,
  enabled       boolean not null default false,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now()
);

comment on table public.provider_registry is
  'Descriptive metadata about genomic/literature providers. Contains no credentials.';

-- ---------------------------------------------------------------------------
-- Search metadata — what was asked, never who asked or any genotype
-- ---------------------------------------------------------------------------
create table if not exists public.search_events (
  id            uuid primary key default gen_random_uuid(),
  query_text    text not null,
  query_kind    text not null check (query_kind in ('gene', 'variant', 'rsid')),
  -- Whether a comparison was possible, so we can see how often providers fail.
  comparison_status text,
  indian_data_available boolean,
  global_data_available boolean,
  created_at    timestamptz not null default now()
);

comment on table public.search_events is
  'Aggregate usage metadata: which identifiers were looked up and whether '
  'providers answered. No user identifiers and no genetic data.';

create index if not exists search_events_created_at_idx
  on public.search_events (created_at desc);

-- ---------------------------------------------------------------------------
-- Literature cache — avoids re-querying external literature APIs
-- ---------------------------------------------------------------------------
create table if not exists public.literature_cache (
  cache_key     text primary key,
  provider_id   text not null,
  query_text    text not null,
  population_context text,
  payload       jsonb not null,
  fetched_at    timestamptz not null default now(),
  expires_at    timestamptz not null
);

comment on table public.literature_cache is
  'Cached literature provider responses. Holds only what the provider returned.';

create index if not exists literature_cache_expires_at_idx
  on public.literature_cache (expires_at);

-- ---------------------------------------------------------------------------
-- Free-form app metadata (feature copy, release notes, banner state, ...)
-- ---------------------------------------------------------------------------
create table if not exists public.app_metadata (
  key           text primary key,
  value         jsonb not null,
  updated_at    timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- Row level security
--
-- Default deny everywhere. Only the two descriptive tables are readable by
-- anon/authenticated clients; writes go through the service role, which
-- bypasses RLS and is never exposed to the browser.
-- ---------------------------------------------------------------------------
alter table public.provider_registry enable row level security;
alter table public.search_events     enable row level security;
alter table public.literature_cache  enable row level security;
alter table public.app_metadata      enable row level security;

drop policy if exists "provider_registry is publicly readable" on public.provider_registry;
create policy "provider_registry is publicly readable"
  on public.provider_registry for select to anon, authenticated using (true);

drop policy if exists "app_metadata is publicly readable" on public.app_metadata;
create policy "app_metadata is publicly readable"
  on public.app_metadata for select to anon, authenticated using (true);

-- search_events and literature_cache intentionally have no policies:
-- with RLS enabled and no policy, anon/authenticated access is denied.

-- ---------------------------------------------------------------------------
-- Seed the provider registry to match backend/app/providers/registry.py
-- ---------------------------------------------------------------------------
insert into public.provider_registry
  (provider_id, label, kind, population_scope, endpoint_env, notes)
values
  ('indian-cohort', 'Indian population cohort service', 'indian_population',
   'indian', 'INDIAN_PROVIDER_ENDPOINT',
   'Aggregate Indian population allele frequencies, served by an external endpoint.'),
  ('global-aggregate', 'Global reference aggregation service', 'global_reference',
   'global', 'GLOBAL_PROVIDER_ENDPOINT',
   'Broad multi-population reference allele frequencies, served by an external endpoint.'),
  ('pubmed', 'PubMed (NCBI E-utilities)', 'literature',
   null, 'PUBMED_BASE_URL',
   'Literature search for a gene or variant with population context.')
on conflict (provider_id) do nothing;
