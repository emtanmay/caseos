-- Optional future authenticated workspace; not connected to v0.2 UI.
-- Run once in your own Supabase SQL editor. No public access policy.
create table if not exists public.research_workspaces (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users(id) on delete cascade default auth.uid(),
  title text not null check (length(title) <= 200),
  report jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
alter table public.research_workspaces enable row level security;
create policy "owner only" on public.research_workspaces for all to authenticated
  using (auth.uid() = owner_id) with check (auth.uid() = owner_id);
revoke all on public.research_workspaces from anon;
grant select, insert, update, delete on public.research_workspaces to authenticated;
