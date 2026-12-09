-- =============================================================================
-- Supabase Row Level Security (RLS) Lockdown Script
-- Run this once in: Supabase Dashboard -> SQL Editor -> New Query -> Run
--
-- Why: Enables RLS on all Django tables in public schema so Supabase's public
-- Data API (anon/authenticated keys) cannot read or modify your tables.
-- Django connects as the privileged postgres role and continues working normally.
-- =============================================================================

DO $$
DECLARE
  r RECORD;
BEGIN
  FOR r IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY;', r.tablename);
  END LOOP;
END $$;
