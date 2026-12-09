# EGID0 — PostGIS remediation attempt and escalation
**Date:** 2026-12-07  
**Production project:** `pijmlbzwbwldsqdsgrsx`

## Result
The attempted least-privilege migration was rejected by PostgreSQL with SQLSTATE 42501: `must be owner of table spatial_ref_sys`. Catalog inspection confirms `public.spatial_ref_sys` is owned by `supabase_admin`, not the connected `postgres` role. All three `public.st_estimatedextent` overloads are also owned by `supabase_admin`.

The failed migration was rolled back. It was not added to the migration history and made no production schema changes. The Security Advisor remains unchanged:
- Critical: RLS disabled on `public.spatial_ref_sys`.
- Warning: PostGIS extension installed in `public`.
- Warning: three SECURITY DEFINER `st_estimatedextent` overloads callable by `anon` and `authenticated`.

## Action taken
Opened GitHub issue #36 to track the required Supabase-managed / extension-owner remediation:
https://github.com/ktg2f7f8f5-boop/EGID0/issues/36

## Safe next step
Obtain supported owner-level remediation from Supabase Support. Do not attempt `ALTER TABLE`, `REVOKE`, extension relocation, or drop/recreate as an application migration while the objects remain owned by `supabase_admin`. After supported remediation, rerun Supabase Security Advisor and verify the actual ACLs and RLS state.

## Other verified release gates
- 0 Auth users and 0 platform ownership records exist. Owner onboarding must use a verified real Auth identity and a controlled audited process; no guessed identity or hard-coded browser secret.
- 0 Edge Functions deployed.
- Voice bucket is private with a 25 MiB limit and audio-only MIME types.
- 20 existing migrations remain recorded; the failed attempt did not add a migration.
- EGID1 remains untouched.
