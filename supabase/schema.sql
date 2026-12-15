-- Radar de Aluguel SC — execute no SQL Editor do Supabase
create extension if not exists pgcrypto;

create table if not exists public.search_profiles (
  id uuid primary key default gen_random_uuid(),
  name text not null default 'Busca principal',
  cities text[] not null default array['São José','Palhoça'],
  property_type text not null default 'apartamento',
  max_rent_condo numeric(12,2) not null default 4000,
  min_bedrooms integer not null default 2,
  min_parking integer not null default 1,
  prefer_furnished boolean not null default true,
  enabled boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists public.listings (
  id uuid primary key default gen_random_uuid(),
  source text not null,
  external_id text,
  title text not null,
  url text not null,
  city text,
  neighborhood text,
  property_type text default 'apartamento',
  rent numeric(12,2),
  condo numeric(12,2),
  iptu numeric(12,2),
  bedrooms integer,
  bathrooms integer,
  parking integer,
  area_m2 numeric(10,2),
  furnished boolean,
  description text,
  image_url text,
  posted_at timestamptz,
  first_seen_at timestamptz not null default now(),
  last_seen_at timestamptz not null default now(),
  is_active boolean not null default true,
  constraint listings_source_url_unique unique(source,url)
);

create table if not exists public.price_history (
  id bigint generated always as identity primary key,
  listing_id uuid not null references public.listings(id) on delete cascade,
  rent numeric(12,2),
  condo numeric(12,2),
  recorded_at timestamptz not null default now()
);

create table if not exists public.favorites (
  id uuid primary key default gen_random_uuid(),
  listing_id uuid not null references public.listings(id) on delete cascade,
  created_at timestamptz not null default now(),
  unique(listing_id)
);

insert into public.search_profiles(name)
select 'São José + Palhoça — apartamentos'
where not exists (select 1 from public.search_profiles);

alter table public.search_profiles enable row level security;
alter table public.listings enable row level security;
alter table public.price_history enable row level security;
alter table public.favorites enable row level security;

-- MVP pessoal: leitura pública dos anúncios e perfil. Não armazene dados pessoais.
-- Para uso privado/multiusuário, substitua por políticas vinculadas a auth.uid().
create policy "read enabled profiles" on public.search_profiles for select using (enabled);
create policy "read listings" on public.listings for select using (true);
create policy "read price history" on public.price_history for select using (true);
create policy "read favorites" on public.favorites for select using (true);

-- Escrita é feita pelo coletor no GitHub Actions usando service_role,
-- armazenada somente em GitHub Actions Secrets, nunca no navegador.
create index if not exists listings_city_idx on public.listings(city);
create index if not exists listings_seen_idx on public.listings(first_seen_at desc);
create index if not exists listings_active_idx on public.listings(is_active);
