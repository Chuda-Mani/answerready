-- AnswerReady database tables (Supabase Postgres).
-- Run once: Supabase dashboard -> SQL Editor -> New query -> paste all of this -> Run.
-- Safe to run again: it only creates what is missing.
--
-- Security: only our backend (the secret key = "service_role") can read or write these tables.
-- The public key ("anon") gets no access at all, and Row Level Security is on as a second lock.

-- One row per website check. The report (score, issues, fixes) is stored as JSON.
create table if not exists public.audits (
  id            text primary key,              -- the id in the report link: /check/<id>
  url           text not null,                 -- the website that was checked
  status        text not null default 'running', -- running, done, blocked, failed
  score         smallint,                      -- 0-100, when the check finished
  report        jsonb,                         -- the full report
  steps         jsonb,                         -- which steps finished, e.g. {"pages": "done"}
  visitor_hash  text,                          -- step 5d: a one-way hash, never the raw IP address
  created_at    timestamptz not null default now(),
  finished_at   timestamptz,
  unlocked_at   timestamptz                    -- step 5c: when an email unlocked the fixes
);
-- Added in step 5c (for databases made before it; harmless otherwise):
alter table public.audits add column if not exists unlocked_at timestamptz;

create index if not exists audits_visitor_created on public.audits (visitor_hash, created_at desc);

-- Step 5c: emails given to unlock the fixes, with the exact consent text the visitor saw.
create table if not exists public.leads (
  id          bigint generated always as identity primary key,
  email       text not null,
  audit_id    text references public.audits (id) on delete set null,
  site_url    text,
  consent     text not null,
  created_at  timestamptz not null default now()
);
create index if not exists leads_email on public.leads (lower(email));

-- Locks
alter table public.audits enable row level security;
alter table public.leads enable row level security;
revoke all on public.audits, public.leads from anon, authenticated;
grant select, insert, update, delete on public.audits, public.leads to service_role;
grant usage, select on all sequences in schema public to service_role;
